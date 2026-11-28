import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest

from backend.decibel_meter import SoundLevel
from backend.events.db_handler import SQLiteHandler
from backend.events.event_manager import Event, SpeedMeasurement
from backend.server_report.bucket_accumulator import TrafficBucketAccumulator

WINDOW_START = 1_793_889_000  # 2026-11-05T14:30:00Z
WINDOW_CLOSED_AT = WINDOW_START + 300 + 60
FRAME = np.zeros((720, 1280, 3), dtype=np.uint8)
MAIN_ZONE = {"name": "Main", "type": "line", "geometry": [[0.2, 0.5], [0.8, 0.5]], "trigger_classes": None}
CONTRACT_PATH = Path(__file__).parent / "server_contract" / "buckets.json"


class EditableZones:
    def __init__(self, *zones_config: dict):
        self.zones_config = list(zones_config)

    def get_zones_config(self):
        return self.zones_config


@pytest.fixture
def zone_source() -> EditableZones:
    return EditableZones(MAIN_ZONE)


@pytest.fixture
def accumulator(zone_source) -> TrafficBucketAccumulator:
    return TrafficBucketAccumulator(zone_source)


def read_frames(accumulator, first_second: int, last_second: int, frames_per_second: int = 2) -> None:
    for second in range(first_second, last_second):
        for frame_index in range(frames_per_second):
            accumulator.record_frame_read(FRAME, WINDOW_START + second + frame_index / frames_per_second)


def crossing(seconds_into_window: float, zone_name="Main", direction="in", class_name="car") -> Event:
    return Event(
        timestamp=WINDOW_START + seconds_into_window,
        zone_name=zone_name,
        event_type="line_cross",
        tracker_id=1,
        class_id=3,
        class_name=class_name,
        confidence=0.9,
        direction=direction,
    )


def measured_crossing(seconds_into_window: float, speed_ms: float | None, noise_db_a: float = 0.0, **crossing_fields):
    measured_event = crossing(seconds_into_window, **crossing_fields)
    if speed_ms is not None:
        measured_event.speed_measurement = SpeedMeasurement(is_valid=True, speed_ms=speed_ms)
    measured_event.noise_level = SoundLevel(db_a=noise_db_a)
    return measured_event


def closed_bucket_fields(accumulator, *field_names: str, now: float = WINDOW_CLOSED_AT) -> list[tuple]:
    return [
        tuple(closed.bucket[field_name] for field_name in field_names)
        for closed in accumulator.pop_closed_buckets(now)
    ]


def test_bucket_sums_crossings_per_direction_and_class_of_its_window(accumulator):
    read_frames(accumulator, 0, 300)
    for event in (crossing(10), crossing(20), crossing(30, direction="out", class_name="truck"), crossing(300)):
        accumulator.handle_event(event)

    closed_buckets = accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)

    assert [closed.bucket for closed in closed_buckets] == [
        {
            "zone_name": "Main",
            "zone_set_hash": accumulator.current_activation.zone_set_hash,
            "start": "2026-11-05T14:30:00Z",
            "duration_s": 300,
            "observed_s": 300,
            "counts": {"in": {"car": 2}, "out": {"truck": 1}},
        }
    ]


def test_window_closes_only_after_the_settle_time(accumulator):
    read_frames(accumulator, 0, 300)

    assert accumulator.pop_closed_buckets(WINDOW_CLOSED_AT - 1) == []
    assert len(accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)) == 1


def test_event_arriving_after_its_window_closed_is_counted_as_late(accumulator):
    read_frames(accumulator, 0, 300)
    accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)

    accumulator.handle_event(crossing(250))

    assert accumulator.late_event_count == 1
    assert accumulator.pop_closed_buckets(WINDOW_CLOSED_AT + 600) == []


def test_bucket_carries_speed_and_noise_histograms_of_measured_vehicles(accumulator):
    read_frames(accumulator, 0, 300)
    for event in (
        measured_crossing(10, speed_ms=13.0, noise_db_a=67.2),
        measured_crossing(20, speed_ms=13.5, noise_db_a=71.0),
        measured_crossing(30, speed_ms=2.0, noise_db_a=55.0, direction="out", class_name="truck"),
        measured_crossing(40, speed_ms=None, noise_db_a=60.0),
        measured_crossing(50, speed_ms=70.0),
    ):
        accumulator.handle_event(event)

    main_bucket = accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)[0].bucket

    assert main_bucket["counts"] == {"in": {"car": 4}, "out": {"truck": 1}}
    assert main_bucket["speed_histogram"] == {"in": {"car": [0] * 9 + [2] + [0] * 29 + [1]}, "out": {"truck": [0, 1]}}
    assert main_bucket["noise_histogram"] == {"in": {"car": [0] * 12 + [1, 1, 1]}, "out": {"truck": [0] * 11 + [1]}}


def test_bucket_without_speed_or_microphone_has_no_histograms(accumulator):
    read_frames(accumulator, 0, 300)
    accumulator.handle_event(measured_crossing(10, speed_ms=None))

    main_bucket = accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)[0].bucket

    assert "speed_histogram" not in main_bucket
    assert "noise_histogram" not in main_bucket


def test_measured_bucket_has_the_fields_of_the_server_contract(accumulator):
    read_frames(accumulator, 0, 300)
    accumulator.handle_event(measured_crossing(10, speed_ms=13.0, noise_db_a=67.2))
    contract_bucket = json.loads(CONTRACT_PATH.read_text())["buckets"][0]

    closed_bucket = accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)[0]

    assert set(closed_bucket.bucket) == set(contract_bucket)
    assert set(closed_bucket.zone_set_activation.as_report()) == set(json.loads(CONTRACT_PATH.read_text())["zone_sets"][0])


def test_observed_seconds_count_each_second_with_a_frame_once(accumulator):
    read_frames(accumulator, 0, 60, frames_per_second=15)
    read_frames(accumulator, 200, 260)

    assert closed_bucket_fields(accumulator, "observed_s", "counts") == [(120, {})]


def test_window_without_frames_gets_no_bucket_even_with_events(accumulator):
    accumulator.handle_event(crossing(10))

    assert accumulator.pop_closed_buckets(WINDOW_CLOSED_AT) == []


def test_zone_added_mid_window_only_gets_the_time_it_existed(accumulator, zone_source):
    read_frames(accumulator, 0, 200)
    zone_source.zones_config = [MAIN_ZONE, MAIN_ZONE | {"name": "Second"}]
    read_frames(accumulator, 200, 300)

    assert closed_bucket_fields(accumulator, "zone_name", "observed_s") == [("Main", 300), ("Second", 100)]


def test_rename_mid_window_gives_two_partial_buckets_with_their_zone_sets(accumulator, zone_source):
    read_frames(accumulator, 0, 150)
    old_hash = accumulator.current_activation.zone_set_hash
    accumulator.handle_event(crossing(10, zone_name="Main"))
    zone_source.zones_config = [MAIN_ZONE | {"name": "Main Crossing"}]
    read_frames(accumulator, 150, 300)
    accumulator.handle_event(crossing(200, zone_name="Main Crossing"))

    closed_buckets = accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)

    assert [(closed.bucket["zone_name"], closed.bucket["observed_s"], closed.bucket["counts"]) for closed in closed_buckets] == [
        ("Main", 150, {"in": {"car": 1}}),
        ("Main Crossing", 150, {"in": {"car": 1}}),
    ]
    assert closed_buckets[0].bucket["zone_set_hash"] == old_hash
    assert closed_buckets[1].zone_set_activation.active_from == WINDOW_START + 150


def test_returning_to_an_earlier_zone_set_is_a_new_activation(accumulator, zone_source):
    read_frames(accumulator, 0, 100)
    first_activation = accumulator.current_activation
    zone_source.zones_config = []
    read_frames(accumulator, 100, 200)
    zone_source.zones_config = [MAIN_ZONE]
    read_frames(accumulator, 200, 300)

    main_closed = accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)[0]

    assert main_closed.zone_set_activation.zone_set_hash == first_activation.zone_set_hash
    assert main_closed.zone_set_activation.active_from == WINDOW_START + 200
    assert main_closed.bucket["observed_s"] == 200


def test_polygon_zones_get_no_bucket(accumulator, zone_source):
    zone_source.zones_config = [MAIN_ZONE, {"name": "Area", "type": "polygon", "geometry": [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3]]}]
    read_frames(accumulator, 0, 300)

    assert closed_bucket_fields(accumulator, "zone_name") == [("Main",)]


def test_open_windows_stay_after_older_ones_close(accumulator):
    read_frames(accumulator, 0, 400)

    assert closed_bucket_fields(accumulator, "start", "observed_s") == [("2026-11-05T14:30:00Z", 300)]
    assert closed_bucket_fields(accumulator, "start", "observed_s", now=WINDOW_CLOSED_AT + 300) == [
        ("2026-11-05T14:35:00Z", 100)
    ]


def test_the_old_sqlite_send_queue_is_dropped(tmp_path):
    stats_db_path = tmp_path / "traffic_stats.db"
    SQLiteHandler(db_path=str(stats_db_path)).stop()
    with sqlite3.connect(stats_db_path) as connection:
        connection.execute("DELETE FROM schema_version WHERE version = 5")
        connection.execute("CREATE TABLE server_buckets (zone_name TEXT)")
        connection.execute("CREATE TABLE server_zone_sets (zone_set_hash TEXT)")

    SQLiteHandler(db_path=str(stats_db_path)).stop()

    with sqlite3.connect(stats_db_path) as connection:
        table_names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert not table_names & {"server_buckets", "server_zone_sets"}


def test_classes_that_are_no_road_users_are_reported_as_unknown(accumulator):
    read_frames(accumulator, 0, 300)
    for class_name in ("car", "dog", "person", "cat", "umbrella"):
        accumulator.handle_event(crossing(10, class_name=class_name))
    accumulator.handle_event(measured_crossing(20, speed_ms=13.0, noise_db_a=67.2, class_name="horse"))

    main_bucket = accumulator.pop_closed_buckets(WINDOW_CLOSED_AT)[0].bucket

    assert main_bucket["counts"] == {"in": {"car": 1, "dog": 1, "person": 1, "unknown": 3}}
    assert set(main_bucket["speed_histogram"]["in"]) == set(main_bucket["noise_histogram"]["in"]) == {"unknown"}
