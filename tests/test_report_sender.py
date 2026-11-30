import numpy as np
import pytest
from fake_report_server import FakeReportServer

from backend.events.event_manager import Event
from backend.server_report.bucket_accumulator import ClosedBucket, TrafficBucketAccumulator, ZoneSetActivation
from backend.server_report.report_sender import (
    MAX_BUCKETS_PER_REQUEST,
    MAX_ZONE_SETS_PER_REQUEST,
    AlreadyPaired,
    QueuedBucket,
    ServerReportSender,
    next_send_slot,
    send_offset_s,
    take_request_buckets,
)
from backend.server_report.server_link import ServerLink, ServerLinkStatus
from backend.zone_manager import MAX_ZONES_PER_DEVICE

WINDOW_START = 1_793_889_000  # 2026-11-05T14:30:00Z
WINDOW_CLOSED_AT = WINDOW_START + 300 + 60
FRAME = np.zeros((720, 1280, 3), dtype=np.uint8)
MAIN_ZONE = {"name": "Main", "type": "line", "geometry": [[0.2, 0.5], [0.8, 0.5]], "trigger_classes": None}


class EditableZones:
    def __init__(self, *zones_config: dict):
        self.zones_config = list(zones_config)

    def get_zones_config(self):
        return self.zones_config


@pytest.fixture
def fake_server() -> FakeReportServer:
    return FakeReportServer()


@pytest.fixture
def paired_link(tmp_path, fake_server) -> ServerLink:
    server_link = ServerLink(tmp_path, http_session=fake_server.session())
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")
    return server_link


@pytest.fixture
def zone_source() -> EditableZones:
    return EditableZones(MAIN_ZONE)


@pytest.fixture
def report_sender(paired_link, zone_source) -> ServerReportSender:
    return ServerReportSender(paired_link, TrafficBucketAccumulator(zone_source), retry_hours=1)


def read_frames(report_sender, window_start: int, first_second: int = 0, last_second: int = 300) -> None:
    for second in range(first_second, last_second):
        report_sender.bucket_accumulator.record_frame_read(FRAME, window_start + second)


def send_at_the_slot_after(report_sender, now: float) -> float:
    offset_s = send_offset_s(report_sender.server_link.state.device_id, report_sender.send_interval_s)
    send_at = next_send_slot(now - 1, offset_s, report_sender.send_interval_s)
    report_sender.run_once(send_at)
    return send_at


def sent_bucket_starts(fake_server) -> list[str]:
    return [bucket["start"] for report in fake_server.reports_to("buckets") for bucket in report.report_body["buckets"]]


def test_closed_window_is_sent_with_its_counts_and_zone_set(report_sender, fake_server):
    read_frames(report_sender, WINDOW_START)
    report_sender.bucket_accumulator.handle_event(Event(WINDOW_START + 42, "Main", "line_cross", 1, 3, "car", 0.9, "in"))

    send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT)

    buckets_body = fake_server.reports_to("buckets")[0].report_body
    assert [(bucket["zone_name"], bucket["counts"]) for bucket in buckets_body["buckets"]] == [("Main", {"in": {"car": 1}})]
    assert [zone_set["active_from"] for zone_set in buckets_body["zone_sets"]] == ["2026-11-05T14:30:00Z"]
    assert buckets_body["zone_sets"][0]["zone_set_hash"] == buckets_body["buckets"][0]["zone_set_hash"]


def test_nothing_is_sent_between_send_slots(report_sender, fake_server):
    read_frames(report_sender, WINDOW_START)
    send_at = send_at_the_slot_after(report_sender, WINDOW_START + 1)
    read_frames(report_sender, WINDOW_START + 300)
    sent_report_count = len(fake_server.received_reports)

    report_sender.run_once(send_at + report_sender.send_interval_s - 1)

    assert len(fake_server.received_reports) == sent_report_count


def test_send_offset_is_stable_and_spread_over_the_whole_interval():
    offsets = [send_offset_s(f"dev_{index:016x}", 300) for index in range(3000)]

    assert send_offset_s("dev_00000000000000aa", 300) == send_offset_s("dev_00000000000000aa", 300)
    assert min(offsets) >= 0 and max(offsets) < 300
    assert all(450 < sum(1 for offset in offsets if minute <= offset < minute + 60) < 750 for minute in range(0, 300, 60))
    assert all(0 <= send_offset_s(f"dev_{index:016x}", 600) < 600 for index in range(200))


def test_send_slot_comes_once_per_interval_at_the_device_offset():
    assert next_send_slot(1000, 70, 300) == 1270
    assert next_send_slot(1270, 70, 300) == 1570
    assert next_send_slot(1269, 70, 600) == 1270


def test_buckets_wait_while_the_server_is_unreachable(report_sender, fake_server):
    read_frames(report_sender, WINDOW_START)
    fake_server.answer_next("buckets", 503, {"error": "unavailable", "message": "down"})
    send_at = send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT)
    assert len(report_sender.queued_buckets) == 1

    report_sender.run_once(send_at + report_sender.send_interval_s)

    assert report_sender.queued_buckets == []
    assert sent_bucket_starts(fake_server) == ["2026-11-05T14:30:00Z", "2026-11-05T14:30:00Z"]


def test_undelivered_bucket_is_dropped_after_the_retry_time(report_sender, fake_server):
    read_frames(report_sender, WINDOW_START)
    for _ in range(20):
        fake_server.answer_next("buckets", 503, {"error": "unavailable", "message": "down"})
    send_at = send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT)

    report_sender.run_once(send_at + 3600 - report_sender.send_interval_s)
    assert len(report_sender.queued_buckets) == 1
    report_sender.run_once(send_at + 3600 + report_sender.send_interval_s)

    assert report_sender.queued_buckets == []


def test_rejected_request_is_dropped_and_later_buckets_still_go(report_sender, fake_server, capsys):
    read_frames(report_sender, WINDOW_START)
    fake_server.answer_next("buckets", 400, {"error": "invalid_field", "message": "bad"})
    send_at = send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT)
    assert report_sender.queued_buckets == []
    assert "dropped 1 buckets: invalid_field: bad" in capsys.readouterr().out

    read_frames(report_sender, WINDOW_START + 300)
    report_sender.run_once(send_at + report_sender.send_interval_s)

    assert sent_bucket_starts(fake_server) == ["2026-11-05T14:30:00Z", "2026-11-05T14:35:00Z"]


def test_backlog_is_sent_in_requests_of_at_most_288_buckets_oldest_first(report_sender, fake_server, zone_source):
    zone_source.zones_config = [MAIN_ZONE | {"name": f"Zone {index:03}"} for index in range(100)]
    for window_index in range(4):
        read_frames(report_sender, WINDOW_START + window_index * 300, 0, 3)

    send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT + 900)

    assert [len(report.report_body["buckets"]) for report in fake_server.reports_to("buckets")] == [288, 112]
    assert sent_bucket_starts(fake_server) == sorted(sent_bucket_starts(fake_server))


def test_revoked_device_stops_sending_and_keeps_its_queue(report_sender, fake_server):
    read_frames(report_sender, WINDOW_START)
    fake_server.answer_next("buckets", 403, {"error": "device_revoked", "message": "unpaired"})
    send_at = send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT)

    report_sender.run_once(send_at + report_sender.send_interval_s)

    assert report_sender.server_link.state.status == ServerLinkStatus.REVOKED
    assert len(fake_server.reports_to("buckets")) == 1
    assert len(report_sender.queued_buckets) == 1


def test_unpaired_device_sends_nothing_and_keeps_nothing(tmp_path, fake_server, zone_source):
    unpaired_link = ServerLink(tmp_path, http_session=fake_server.session())
    idle_sender = ServerReportSender(unpaired_link, TrafficBucketAccumulator(zone_source))
    read_frames(idle_sender, WINDOW_START)

    send_at_the_slot_after(idle_sender, WINDOW_CLOSED_AT)

    assert fake_server.received_reports == []
    assert idle_sender.queued_buckets == []
    assert idle_sender.bucket_accumulator.window_tallies == {}


def test_pairing_sends_zone_set_and_snapshot_on_the_next_pass(tmp_path, fake_server, zone_source):
    unpaired_link = ServerLink(tmp_path, http_session=fake_server.session())
    pairing_sender = ServerReportSender(unpaired_link, TrafficBucketAccumulator(zone_source))
    read_frames(pairing_sender, WINDOW_START, 0, 1)
    pairing_sender.run_once(WINDOW_START + 1)

    pairing_sender.pair("https://localtraffic.test/pair/K7M4-Q2XP")
    pairing_sender.run_once(WINDOW_START + 2)

    assert [len(report.report_body["zone_sets"]) for report in fake_server.reports_to("buckets")] == [1]
    assert len(fake_server.reports_to("snapshots")) == 1


def test_second_pairing_is_refused_without_asking_the_server(report_sender, fake_server):
    pair_requests_before = len(fake_server.reports_to("pair"))

    with pytest.raises(AlreadyPaired):
        report_sender.pair("https://localtraffic.test/pair/X")

    assert len(fake_server.reports_to("pair")) == pair_requests_before


def test_snapshot_is_sent_at_the_first_slot_after_a_zone_change_and_after_a_day(report_sender, fake_server, zone_source):
    read_frames(report_sender, WINDOW_START, 0, 1)
    send_at = send_at_the_slot_after(report_sender, WINDOW_START + 1)
    report_sender.run_once(send_at + 3600)
    assert [report.headers["X-Captured-At"] for report in fake_server.reports_to("snapshots")] == [
        fake_server.reports_to("snapshots")[0].headers["X-Captured-At"]
    ]

    zone_source.zones_config = [MAIN_ZONE | {"name": "Main Crossing"}]
    read_frames(report_sender, WINDOW_START + 3700, 0, 1)
    report_sender.run_once(send_at + 4200)
    report_sender.run_once(send_at + 86_400 + 4200)

    assert len(fake_server.reports_to("snapshots")) == 3


def test_unpairing_drops_waiting_buckets_and_the_token(report_sender, fake_server, tmp_path):
    read_frames(report_sender, WINDOW_START)
    fake_server.answer_next("buckets", 503, {"error": "unavailable", "message": "down"})
    send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT)

    report_sender.unpair()

    assert report_sender.queued_buckets == []
    assert not (tmp_path / "device_token").exists()


def test_rename_in_a_backlog_never_sends_an_older_zone_set_after_a_newer_one(
    report_sender, fake_server, zone_source, capsys
):
    zone_source.zones_config = [MAIN_ZONE | {"name": f"Zone {index:02}"} for index in range(MAX_ZONES_PER_DEVICE)]
    backlog_window_count = MAX_BUCKETS_PER_REQUEST // MAX_ZONES_PER_DEVICE
    for window_index in range(backlog_window_count):
        read_frames(report_sender, WINDOW_START + window_index * 300)
    last_window_start = WINDOW_START + backlog_window_count * 300
    read_frames(report_sender, last_window_start, 0, 100)
    # in the last window the last zone by name, only in the older zone set, falls behind the 288 cut; its new name
    # sorts first
    zone_source.zones_config = [MAIN_ZONE | {"name": "A renamed"}] + zone_source.zones_config[:-1]
    read_frames(report_sender, last_window_start, 100, 300)

    send_at_the_slot_after(report_sender, last_window_start + 300 + 60)

    bucket_answers = [report.report_body for report in fake_server.reports_to("buckets")]
    assert len(bucket_answers) == 2
    assert "dropped" not in capsys.readouterr().out
    for buckets_body in bucket_answers:
        assert {bucket["zone_set_hash"] for bucket in buckets_body["buckets"]} <= {
            zone_set["zone_set_hash"] for zone_set in buckets_body["zone_sets"]
        }


def test_zone_set_without_buckets_still_reaches_the_server(report_sender, fake_server, zone_source):
    read_frames(report_sender, WINDOW_START)
    send_at = send_at_the_slot_after(report_sender, WINDOW_CLOSED_AT)
    zone_source.zones_config = []
    read_frames(report_sender, WINDOW_START + 300)

    report_sender.run_once(send_at + report_sender.send_interval_s)
    report_sender.run_once(send_at + 2 * report_sender.send_interval_s)

    sent_zone_sets = [report.report_body["zone_sets"] for report in fake_server.reports_to("buckets")]
    assert [[len(zone_set["zones"]) for zone_set in zone_sets] for zone_sets in sent_zone_sets] == [[1], [0]]
    assert fake_server.reports_to("buckets")[-1].report_body["buckets"] == []


def test_request_refers_to_fewer_zone_sets_than_the_server_accepts():
    queued_buckets = [
        QueuedBucket(ClosedBucket({"start": index}, ZoneSetActivation(f"sha256:{index}", WINDOW_START + index, {})), 0)
        for index in range(120)
    ]

    request_buckets = take_request_buckets(queued_buckets)

    assert len({queued.closed_bucket.zone_set_activation.active_from for queued in request_buckets}) == (
        MAX_ZONE_SETS_PER_REQUEST - 1
    )
