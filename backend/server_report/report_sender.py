import hashlib
import threading
import time
from dataclasses import dataclass

import cv2

from backend.server_report.bucket_accumulator import (
    ClosedBucket,
    TrafficBucketAccumulator,
    ZoneSetActivation,
    format_utc_seconds,
)
from backend.server_report.server_link import (
    PairingFailure,
    ServerLink,
    ServerLinkState,
    ServerLinkStatus,
    ServerUnreachable,
    describe_rejection,
)


class AlreadyPaired(PairingFailure):
    pass


MAX_BUCKETS_PER_REQUEST = 288
MAX_ZONE_SETS_PER_REQUEST = 50
SNAPSHOT_INTERVAL_S = 86_400
SNAPSHOT_MAX_WIDTH = 1280
SNAPSHOT_JPEG_QUALITY = 80
DEFAULT_SEND_INTERVAL_S = 300
DEFAULT_RETRY_HOURS = 24.0
# a rejected request is dropped: retrying the same body can't succeed; 401 / 403 / 410 stop sending instead
DROPPED_REQUEST_STATUSES = {400, 409, 413}


def send_offset_s(device_id: str, send_interval_s: int) -> int:
    """Fixed per device and spread evenly over the send interval, so devices don't all send in the same second."""
    return int(hashlib.sha256(device_id.encode()).hexdigest(), 16) % send_interval_s


def next_send_slot(now: float, offset_s: int, send_interval_s: int) -> float:
    return ((now - offset_s) // send_interval_s + 1) * send_interval_s + offset_s


def encode_snapshot(frame) -> bytes:
    frame_height, frame_width = frame.shape[:2]
    if frame_width > SNAPSHOT_MAX_WIDTH:
        frame = cv2.resize(frame, (SNAPSHOT_MAX_WIDTH, round(frame_height * SNAPSHOT_MAX_WIDTH / frame_width)))
    _, jpeg_buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, SNAPSHOT_JPEG_QUALITY])
    return jpeg_buffer.tobytes()


@dataclass
class QueuedBucket:
    closed_bucket: ClosedBucket
    queued_at: float


def take_request_buckets(queued_buckets: list[QueuedBucket]) -> list[QueuedBucket]:
    """From the front of the queue, within the server's limits; one zone set place stays free for the current one."""
    request_buckets: list[QueuedBucket] = []
    activation_starts: set[float] = set()
    for queued in queued_buckets[:MAX_BUCKETS_PER_REQUEST]:
        activation_starts.add(queued.closed_bucket.zone_set_activation.active_from)
        if len(activation_starts) >= MAX_ZONE_SETS_PER_REQUEST:
            break
        request_buckets.append(queued)
    return request_buckets


def build_buckets_report(closed_buckets: list[ClosedBucket], zone_set_activations: list[ZoneSetActivation]) -> dict:
    """The buckets and the zone set activations, oldest first, as the server must store them in order."""
    activations_by_start = {activation.active_from: activation for activation in zone_set_activations}
    return {
        "zone_sets": [activations_by_start[active_from].as_report() for active_from in sorted(activations_by_start)],
        "buckets": [closed.bucket for closed in closed_buckets],
    }


class ServerReportSender:
    """At the device's send slot, delivers the closed buckets of the accumulator; retries them for a limited time."""

    def __init__(
        self,
        server_link: ServerLink,
        bucket_accumulator: TrafficBucketAccumulator,
        send_interval_s: int = DEFAULT_SEND_INTERVAL_S,
        retry_hours: float = DEFAULT_RETRY_HOURS,
    ):
        self.server_link = server_link
        self.bucket_accumulator = bucket_accumulator
        self.send_interval_s = send_interval_s
        self.retry_hours = retry_hours
        self.queued_buckets: list[QueuedBucket] = []
        self.next_send_at = 0.0
        self.last_snapshot_at: float | None = None
        self.snapshot_zone_set_hash: str | None = None
        self.delivered_activation: ZoneSetActivation | None = None
        self.queue_lock = threading.Lock()
        self.stop_requested = threading.Event()
        self.worker_thread: threading.Thread | None = None

    def is_reporting(self) -> bool:
        return self.server_link.is_paired and self.server_link.state.status == ServerLinkStatus.ACTIVE

    def run_once(self, now: float) -> None:
        """Under the queue lock, so a pairing in between can't have its reset of the send slot overwritten."""
        with self.queue_lock:
            if now < self.next_send_at:
                return
            self.next_send_at = next_send_slot(
                now, send_offset_s(self.server_link.state.device_id, self.send_interval_s), self.send_interval_s
            )
            closed_buckets = self.bucket_accumulator.pop_closed_buckets(now)
            if not self.server_link.is_paired:
                self.queued_buckets = []
                return
            oldest_kept_at = now - self.retry_hours * 3600
            self.queued_buckets = [queued for queued in self.queued_buckets if queued.queued_at >= oldest_kept_at]
            self.queued_buckets += [QueuedBucket(closed_bucket, now) for closed_bucket in closed_buckets]
            if self.is_reporting():
                self.send_queued_buckets()
            if self.is_reporting() and self.is_snapshot_due(now):
                self.send_snapshot(now)

    def send_queued_buckets(self) -> None:
        """Oldest first; stops at the first request that may succeed later, so the order is kept. The last request
        also carries the current zone set, so the server learns of a change even when no bucket refers to it."""
        while True:
            request_buckets = take_request_buckets(self.queued_buckets)
            is_last_request = len(request_buckets) == len(self.queued_buckets)
            zone_set_activations = [queued.closed_bucket.zone_set_activation for queued in request_buckets]
            current_activation = self.bucket_accumulator.current_activation
            is_current_activation_new = current_activation not in (None, self.delivered_activation)
            if is_last_request and is_current_activation_new:
                zone_set_activations.append(current_activation)
            if not zone_set_activations:
                return
            closed_buckets = [queued.closed_bucket for queued in request_buckets]
            try:
                bucket_answer = self.server_link.post_report(
                    "buckets", build_buckets_report(closed_buckets, zone_set_activations)
                )
            except ServerUnreachable:
                return
            if bucket_answer.status_code in DROPPED_REQUEST_STATUSES:
                rejection = describe_rejection(bucket_answer.answer_body, bucket_answer.status_code)
                print(f"Server rejected a report, dropped {len(request_buckets)} buckets: {rejection}")
            elif bucket_answer.status_code != 200:
                return
            del self.queued_buckets[: len(request_buckets)]
            if is_last_request:
                self.delivered_activation = current_activation
                return

    def is_snapshot_due(self, now: float) -> bool:
        current_activation = self.bucket_accumulator.current_activation
        if current_activation is None or self.bucket_accumulator.latest_frame is None:
            return False
        return (
            self.last_snapshot_at is None
            or now - self.last_snapshot_at >= SNAPSHOT_INTERVAL_S
            or current_activation.zone_set_hash != self.snapshot_zone_set_hash
        )

    def send_snapshot(self, now: float) -> None:
        zone_set_hash = self.bucket_accumulator.current_activation.zone_set_hash
        try:
            snapshot_answer = self.server_link.post_snapshot(
                encode_snapshot(self.bucket_accumulator.latest_frame), format_utc_seconds(now), zone_set_hash
            )
        except ServerUnreachable:
            return
        if snapshot_answer.status_code == 200:
            self.last_snapshot_at = now
            self.snapshot_zone_set_hash = zone_set_hash

    def pair(self, pairing_input: str) -> ServerLinkState:
        """The next pass sends the zone set and the snapshot instead of waiting for the slot set while unpaired.
        Under the queue lock, so two pairing requests at once can't both register the device."""
        with self.queue_lock:
            if self.server_link.is_paired:
                raise AlreadyPaired("already paired, unpair first")
            link_state = self.server_link.pair(pairing_input)
            self.next_send_at = 0.0
            return link_state

    def unpair(self) -> None:
        """Under the queue lock, so a send in progress can't write the link state back or read the deleted token."""
        with self.queue_lock:
            self.server_link.unpair()
            self.queued_buckets = []
            self.delivered_activation = None

    def run_until_stopped(self) -> None:
        while not self.stop_requested.wait(1):
            try:
                self.run_once(time.time())
            except Exception as unexpected_error:  # keep reporting alive; the loop retries next second
                print(f"Server report sender error: {unexpected_error}")

    def start(self) -> None:
        self.worker_thread = threading.Thread(target=self.run_until_stopped, name="server-report-sender", daemon=True)
        self.worker_thread.start()

    def stop(self) -> None:
        self.stop_requested.set()
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
