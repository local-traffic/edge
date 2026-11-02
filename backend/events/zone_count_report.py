import json
from dataclasses import asdict

from .event_manager import Event


def count_key_of(event: Event) -> str:
    return event.direction if event.event_type == "line_cross" else event.event_type


def find_count_mismatches(actual_counts: dict, expected_counts: dict, tolerance: int = 0) -> list[str]:
    """Compare counts of the zones listed in expected_counts; a class missing on either side counts as 0."""
    mismatches = []
    for zone_name, expected_zone_counts in expected_counts.items():
        actual_zone_counts = actual_counts.get(zone_name, {})
        for count_key in sorted(set(expected_zone_counts) | set(actual_zone_counts)):
            expected_class_counts = expected_zone_counts.get(count_key) or {}
            actual_class_counts = actual_zone_counts.get(count_key, {})
            for class_name in sorted(set(expected_class_counts) | set(actual_class_counts)):
                expected_count = expected_class_counts.get(class_name, 0)
                actual_count = actual_class_counts.get(class_name, 0)
                if abs(actual_count - expected_count) > tolerance:
                    mismatches.append(
                        f"{zone_name} / {count_key} / {class_name}: expected {expected_count}, got {actual_count}"
                    )
    return mismatches


class ZoneCountReport:
    """Collects dispatched events and writes per-zone counts as JSON at the end of a run."""

    def __init__(self):
        self.received_events: list[Event] = []

    def handle_event(self, event: Event):
        self.received_events.append(event)

    def zone_counts(self) -> dict[str, dict[str, dict[str, int]]]:
        """{zone_name: {"in" | "out" | "zone_enter" | "zone_exit": {class_name: count}}}"""
        counts_by_zone = {}
        for event in self.received_events:
            class_counts = counts_by_zone.setdefault(event.zone_name, {}).setdefault(count_key_of(event), {})
            class_counts[event.class_name] = class_counts.get(event.class_name, 0) + 1
        return counts_by_zone

    def write_json(self, report_path: str, run_summary: dict):
        report = {
            **run_summary,
            "zones": self.zone_counts(),
            "events": [
                {
                    "zone_name": event.zone_name,
                    "event_type": event.event_type,
                    "direction": event.direction,
                    "class_name": event.class_name,
                    "tracker_id": int(event.tracker_id),
                    "confidence": round(float(event.confidence), 3),
                    "speed": asdict(event.speed_measurement),
                }
                for event in self.received_events
            ],
        }
        with open(report_path, "w") as report_file:
            json.dump(report, report_file, indent=2)
