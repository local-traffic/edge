import json
import stat
from pathlib import Path

import pytest

from backend.server_report.server_link import (
    REPORTED_CLASSES,
    PairingFailure,
    ServerLink,
    ServerLinkStatus,
    build_zone_set,
    hash_zone_set,
    parse_pairing_input,
)
from fake_report_server import DEVICE_TOKEN, FakeReportServer

CONTRACT_DIR = Path(__file__).parent / "server_contract"
ZONES_CONFIG = [
    {"id": "x", "name": "Main Crossing", "type": "line", "geometry": [[0.21, 0.55], [0.78, 0.61]],
     "trigger_classes": ["car"], "store_picture": True},
]


@pytest.fixture
def fake_server() -> FakeReportServer:
    return FakeReportServer()


@pytest.fixture
def server_link(tmp_path, fake_server) -> ServerLink:
    return ServerLink(tmp_path, http_session=fake_server.session())


def key_shape(json_value):
    if isinstance(json_value, dict):
        return {key: key_shape(child) for key, child in json_value.items() if key not in ("counts", "zones", "buckets")}
    return None


@pytest.mark.parametrize(
    ("pairing_input", "expected"),
    [
        ("https://localtraffic.test/pair/K7M4-Q2XP", ("https://localtraffic.test", "K7M4-Q2XP")),
        ("http://192.168.1.20:8000/pair/K7M4Q2XP/", ("http://192.168.1.20:8000", "K7M4Q2XP")),
        ("  k7m4-q2xp ", ("https://localtraffic.live", "k7m4-q2xp")),
    ],
)
def test_pairing_input_gives_server_and_code(pairing_input, expected):
    assert parse_pairing_input(pairing_input) == expected


def test_pairing_stores_the_device_and_a_token_only_the_owner_reads(server_link, fake_server, tmp_path):
    link_state = server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")

    assert link_state.device_id == "dev_00000000000000aa"
    assert link_state.owner_name == "Jana N."
    assert link_state.status == ServerLinkStatus.ACTIVE
    assert server_link.is_paired
    assert (tmp_path / "device_token").read_text() == DEVICE_TOKEN
    assert stat.S_IMODE((tmp_path / "device_token").stat().st_mode) == 0o600
    assert fake_server.reports_to("pair")[0].report_body["pairing_code"] == "K7M4-Q2XP"


def test_pairing_state_survives_a_restart(server_link, fake_server, tmp_path):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")

    restarted_link = ServerLink(tmp_path, http_session=fake_server.session())

    assert restarted_link.is_paired
    assert restarted_link.state.server_url == "https://localtraffic.test"
    assert restarted_link.post_report("buckets", {"buckets": []}).status_code == 200


def test_rejected_pairing_explains_why_and_stays_unpaired(server_link, fake_server):
    fake_server.answer_next("pair", 410, {"error": "code_expired", "message": "pairing code expired, create a new one"})

    with pytest.raises(PairingFailure, match="expired"):
        server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")

    assert not server_link.is_paired


def test_plain_http_server_pairs(tmp_path):
    http_server = FakeReportServer(base_url="http://localtraffic.test")
    http_link = ServerLink(tmp_path, http_session=http_server.session())

    http_link.pair("http://localtraffic.test/pair/K7M4Q2XP")

    assert (http_link.is_paired, http_link.state.server_url) == (True, "http://localtraffic.test")


def test_server_address_other_than_http_is_refused(server_link):
    with pytest.raises(PairingFailure, match="http:// or https://"):
        server_link.pair("ftp://localtraffic.test/pair/K7M4Q2XP")

    assert not server_link.is_paired


def test_envelope_matches_the_server_contract(server_link, fake_server):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")

    server_link.post_report("buckets", {"zone_sets": [], "buckets": []})

    sent_body = fake_server.reports_to("buckets")[0].report_body
    contract_body = json.loads((CONTRACT_DIR / "buckets.json").read_text())
    assert key_shape(sent_body) == key_shape(contract_body)
    assert sent_body["sent_at"].endswith("Z")
    assert fake_server.reports_to("buckets")[0].headers["Authorization"] == f"Bearer {DEVICE_TOKEN}"


def test_pair_request_matches_the_server_contract(server_link, fake_server):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")

    contract_body = json.loads((CONTRACT_DIR / "pair.json").read_text())
    assert set(fake_server.reports_to("pair")[0].report_body) == set(contract_body)
    assert "Authorization" not in fake_server.reports_to("pair")[0].headers


def test_zone_set_matches_the_contract_shape_and_hash_is_stable():
    zone_set = build_zone_set(ZONES_CONFIG, 1280, 720)
    contract_zone = json.loads((CONTRACT_DIR / "buckets.json").read_text())["zone_sets"][0]["zones"][0]

    assert set(zone_set["zones"][0]) == set(contract_zone)
    assert zone_set["frame"] == {"width": 1280, "height": 720}
    assert hash_zone_set(zone_set) == hash_zone_set(build_zone_set(list(reversed(ZONES_CONFIG)), 1280, 720))
    assert hash_zone_set(zone_set).startswith("sha256:")


def test_polygon_zones_are_not_reported():
    polygon_zone = {"id": "p", "name": "Parking", "type": "polygon", "geometry": [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3]]}

    zone_set = build_zone_set(ZONES_CONFIG + [polygon_zone], 1280, 720)

    assert [reported_zone["name"] for reported_zone in zone_set["zones"]] == ["Main Crossing"]


@pytest.mark.parametrize(
    ("http_status", "error_code", "expected_status"),
    [
        (401, "bad_token", ServerLinkStatus.NOT_PAIRED),
        (403, "device_revoked", ServerLinkStatus.REVOKED),
        (410, "format_retired", ServerLinkStatus.UPDATE_NEEDED),
    ],
)
def test_server_answers_change_the_link_status(server_link, fake_server, http_status, error_code, expected_status):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")
    fake_server.answer_next("buckets", http_status, {"error": error_code, "message": "m"})

    server_link.post_report("buckets", {"buckets": []})

    assert server_link.state.status == expected_status
    assert server_link.state.last_error == f"{error_code}: m"


def test_deprecation_notice_is_kept_for_the_status_page(server_link, fake_server):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")
    fake_server.answer_next("buckets", 200, {"accepted": 0, "notice": "format_deprecated"})

    server_link.post_report("buckets", {"buckets": []})

    assert server_link.state.notice == "format_deprecated"


def test_snapshot_carries_its_metadata_headers_and_the_token(server_link, fake_server):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")

    snapshot_answer = server_link.post_snapshot(b"\xff\xd8\xff\xe0jpeg", "2026-11-05T14:30:00Z", "sha256:zones")

    snapshot_headers = fake_server.reports_to("snapshots")[0].headers
    assert snapshot_answer.status_code == 200
    assert (snapshot_headers["X-Zone-Set-Hash"], snapshot_headers["X-Captured-At"]) == ("sha256:zones", "2026-11-05T14:30:00Z")
    assert snapshot_headers["Authorization"] == f"Bearer {DEVICE_TOKEN}"


def test_unpairing_tells_the_server_and_forgets_token_and_device(server_link, fake_server, tmp_path):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")

    server_link.unpair()

    assert fake_server.reports_to("unpair")
    assert not server_link.is_paired
    assert not (tmp_path / "device_token").exists()


def test_reports_never_follow_redirects(server_link, fake_server, monkeypatch):
    server_link.pair("https://localtraffic.test/pair/K7M4-Q2XP")
    sent_options = []
    original_post = server_link.http_session.post
    monkeypatch.setattr(
        server_link.http_session, "post", lambda *args, **options: sent_options.append(options) or original_post(*args, **options)
    )

    server_link.post_report("buckets", {"buckets": []})

    assert sent_options[0]["allow_redirects"] is False


@pytest.mark.parametrize(
    ("trigger_classes", "reported_classes"),
    [
        (None, ["bicycle", "bus", "car", "dog", "motorcycle", "person", "train", "truck", "unknown"]),
        (["truck", "car", "cat", "handbag"], ["car", "truck", "unknown"]),
        (["cat"], ["unknown"]),
    ],
)
def test_zone_set_names_road_user_classes_and_unknown_for_the_rest(trigger_classes, reported_classes):
    zone_config = ZONES_CONFIG[0] | {"trigger_classes": trigger_classes}

    assert build_zone_set([zone_config], 1280, 720)["zones"][0]["trigger_classes"] == reported_classes


def test_reported_classes_match_the_shared_contract():
    assert list(REPORTED_CLASSES) == json.loads((CONTRACT_DIR / "reported_classes.json").read_text())
