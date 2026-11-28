import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np

from backend.events.event_manager import Event
from backend.events.zone_count_report import count_key_of
from backend.server_report.server_link import build_zone_set, hash_zone_set, reported_class_of

BUCKET_DURATION_S = 300
BUCKET_SETTLE_S = 60
SPEED_BIN_KMH = 5
NOISE_BIN_DB = 5
MAX_SPEED_BINS = 40
MAX_NOISE_BINS = 30
KMH_PER_MS = 3.6


def window_start_of(timestamp: float) -> int:
    return int(timestamp // BUCKET_DURATION_S * BUCKET_DURATION_S)


def format_utc_seconds(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def add_to_histogram(histogram: dict, count_key: str, class_name: str, bin_index: int, max_bins: int) -> None:
    class_bins = histogram.setdefault(count_key, {}).setdefault(class_name, [])
    bin_index = min(bin_index, max_bins - 1)
    class_bins.extend([0] * (bin_index + 1 - len(class_bins)))
    class_bins[bin_index] += 1


@dataclass
class ZoneSetActivation:
    zone_set_hash: str
    active_from: float
    zone_set: dict

    @property
    def zone_names(self) -> set[str]:
        return {zone["name"] for zone in self.zone_set["zones"]}

    def as_report(self) -> dict:
        return {"zone_set_hash": self.zone_set_hash, "active_from": format_utc_seconds(self.active_from)} | self.zone_set


@dataclass
class ClosedBucket:
    """A bucket ready for the server, with the zone set activation its zone belongs to."""

    bucket: dict
    zone_set_activation: ZoneSetActivation


@dataclass
class WindowTally:
    read_seconds_by_activation: list[tuple[ZoneSetActivation, set[int]]] = field(default_factory=list)
    counts_by_zone: dict[str, dict] = field(default_factory=dict)
    histograms_by_zone: dict[str, dict] = field(default_factory=dict)

    def add_read_second(self, zone_set_activation: ZoneSetActivation, read_second: int) -> None:
        if not self.read_seconds_by_activation or self.read_seconds_by_activation[-1][0] is not zone_set_activation:
            self.read_seconds_by_activation.append((zone_set_activation, set()))
        self.read_seconds_by_activation[-1][1].add(read_second)

    def add_event(self, event: Event) -> None:
        count_key = count_key_of(event)
        class_name = reported_class_of(event.class_name)
        class_counts = self.counts_by_zone.setdefault(event.zone_name, {}).setdefault(count_key, {})
        class_counts[class_name] = class_counts.get(class_name, 0) + 1
        zone_histograms = self.histograms_by_zone.setdefault(event.zone_name, {})
        if event.speed_measurement.is_valid:
            speed_bin = int(event.speed_measurement.speed_ms * KMH_PER_MS // SPEED_BIN_KMH)
            speed_histogram = zone_histograms.setdefault("speed_histogram", {})
            add_to_histogram(speed_histogram, count_key, class_name, speed_bin, MAX_SPEED_BINS)
        # 0 dB(A) is the level of an event recorded without a microphone, so it is no measurement
        if event.noise_level.db_a > 0:
            noise_bin = int(event.noise_level.db_a // NOISE_BIN_DB)
            noise_histogram = zone_histograms.setdefault("noise_histogram", {})
            add_to_histogram(noise_histogram, count_key, class_name, noise_bin, MAX_NOISE_BINS)

    def close(self, window_start: int) -> list[ClosedBucket]:
        """One bucket per zone with observed seconds; it refers to the latest activation containing the zone. Ordered by
        that activation first, so a request cut out of a backlog never sends a zone set older than one sent before."""
        observed_s_by_zone: dict[str, int] = {}
        activation_by_zone: dict[str, ZoneSetActivation] = {}
        for zone_set_activation, read_seconds in self.read_seconds_by_activation:
            for zone_name in zone_set_activation.zone_names:
                observed_s_by_zone[zone_name] = observed_s_by_zone.get(zone_name, 0) + len(read_seconds)
                activation_by_zone[zone_name] = zone_set_activation
        return [
            ClosedBucket(
                {
                    "zone_name": zone_name,
                    "zone_set_hash": activation_by_zone[zone_name].zone_set_hash,
                    "start": format_utc_seconds(window_start),
                    "duration_s": BUCKET_DURATION_S,
                    "observed_s": min(observed_s, BUCKET_DURATION_S),
                    "counts": self.counts_by_zone.get(zone_name, {}),
                    **self.histograms_by_zone.get(zone_name, {}),
                },
                activation_by_zone[zone_name],
            )
            for zone_name, observed_s in sorted(
                observed_s_by_zone.items(), key=lambda zone_entry: (activation_by_zone[zone_entry[0]].active_from, zone_entry[0])
            )
        ]


class TrafficBucketAccumulator:
    """Event listener that sums events and frame reads into 5-minute windows aligned to the clock."""

    def __init__(self, zone_source):
        self.zone_source = zone_source
        self.window_tallies: dict[int, WindowTally] = {}
        self.first_open_window_start = 0
        self.current_activation: ZoneSetActivation | None = None
        self.last_read_second: int | None = None
        self.latest_frame: np.ndarray | None = None
        self.late_event_count = 0
        self.tally_lock = threading.Lock()

    def handle_event(self, event: Event) -> None:
        window_start = window_start_of(event.timestamp)
        with self.tally_lock:
            if window_start < self.first_open_window_start:
                self.late_event_count += 1
                return
            self.window_tallies.setdefault(window_start, WindowTally()).add_event(event)

    def record_frame_read(self, frame: np.ndarray, read_at: float) -> None:
        self.latest_frame = frame
        read_second = int(read_at)
        if read_second == self.last_read_second:
            return
        self.last_read_second = read_second
        frame_height, frame_width = frame.shape[:2]
        zone_set = build_zone_set(self.zone_source.get_zones_config(), frame_width, frame_height)
        zone_set_hash = hash_zone_set(zone_set)
        window_start = window_start_of(read_at)
        with self.tally_lock:
            if self.current_activation is None or self.current_activation.zone_set_hash != zone_set_hash:
                self.current_activation = ZoneSetActivation(zone_set_hash, read_at, zone_set)
            if window_start >= self.first_open_window_start:
                self.window_tallies.setdefault(window_start, WindowTally()).add_read_second(
                    self.current_activation, read_second
                )

    def pop_closed_buckets(self, now: float) -> list[ClosedBucket]:
        """Buckets of the windows that ended at least BUCKET_SETTLE_S ago, oldest first; later events are late."""
        closed_before = window_start_of(now - BUCKET_SETTLE_S)
        closed_buckets = []
        with self.tally_lock:
            for window_start in sorted(self.window_tallies):
                if window_start >= closed_before:
                    break
                closed_buckets += self.window_tallies.pop(window_start).close(window_start)
            self.first_open_window_start = max(self.first_open_window_start, closed_before)
        return closed_buckets
