import json

from backend.events.event_manager import Event
from backend.events.zone_count_report import ZoneCountReport, find_count_mismatches


def new_event(zone_name, event_type, class_name="car", direction=None):
    return Event(
        timestamp=0.0, zone_name=zone_name, event_type=event_type, tracker_id=1,
        class_id=3, class_name=class_name, confidence=0.9, direction=direction,
    )


def test_counts_line_crossings_by_direction_and_zone_events_by_type():
    zone_count_report = ZoneCountReport()
    for event in [
        new_event("Main Crossing", "line_cross", direction="in"),
        new_event("Main Crossing", "line_cross", direction="in"),
        new_event("Main Crossing", "line_cross", class_name="bicycle", direction="out"),
        new_event("Road polygon", "zone_enter"),
    ]:
        zone_count_report.handle_event(event)

    assert zone_count_report.zone_counts() == {
        "Main Crossing": {"in": {"car": 2}, "out": {"bicycle": 1}},
        "Road polygon": {"zone_enter": {"car": 1}},
    }


def test_write_json_contains_run_summary_counts_and_events(tmp_path):
    zone_count_report = ZoneCountReport()
    zone_count_report.handle_event(new_event("Main Crossing", "line_cross", direction="in"))
    report_path = tmp_path / "report.json"

    zone_count_report.write_json(str(report_path), {"frames": 10})

    written_report = json.loads(report_path.read_text())
    assert written_report["frames"] == 10
    assert written_report["zones"] == {"Main Crossing": {"in": {"car": 1}}}
    assert written_report["events"][0]["direction"] == "in"


def test_matching_counts_have_no_mismatches():
    counts = {"Main Crossing": {"in": {"car": 2}}}
    assert find_count_mismatches(counts, counts) == []


def test_unexpected_class_and_missing_count_are_mismatches():
    actual_counts = {"Main Crossing": {"in": {"car": 2, "person": 1}}}
    expected_counts = {"Main Crossing": {"in": {"car": 2}, "out": {"car": 1}}}

    assert find_count_mismatches(actual_counts, expected_counts) == [
        "Main Crossing / in / person: expected 0, got 1",
        "Main Crossing / out / car: expected 1, got 0",
    ]


def test_tolerance_allows_small_differences():
    actual_counts = {"Main Crossing": {"in": {"car": 4}}}
    expected_counts = {"Main Crossing": {"in": {"car": 5}}}

    assert find_count_mismatches(actual_counts, expected_counts, tolerance=1) == []
    assert find_count_mismatches(actual_counts, expected_counts, tolerance=0) != []


def test_zones_not_listed_in_expected_are_ignored():
    actual_counts = {"Other zone": {"in": {"car": 9}}}
    assert find_count_mismatches(actual_counts, {"Main Crossing": {}}) == []
