"""End-to-end test of server reporting: the edge counts a test video and reports to a local server.

Starts the localtraffic.live server from ../server/ (needs its Postgres container: ../server/scripts/dev.sh db), creates
an owner and a pairing code, runs the edge headless on a looping test video in test_results/server_e2e/, pairs it
through the edge API like the /server page does, then waits until a zone set, a snapshot and count buckets reached
the server and compares every bucket with the events in the edge's own traffic_stats.db.

usage: uv run python scripts/server_e2e.py [--video test_videos/cars_6_bike.avi] [--timeout_minutes 12]
                                          [--soak_minutes 60] [--fps_limit 15] [--rough_speed_calibration]
The first buckets arrive 6-11 minutes after the start (5-minute window + 60 s settle + the device's send slot).
--soak_minutes keeps both running after the first buckets: every new bucket is compared with the edge's events, and
the run fails when no new bucket arrives for DELIVERY_STALL_LIMIT_S. Meanwhile the owner's statistics page is on
http://127.0.0.1:8077/d/<device_id>; the owner sees it with the printed sessionid cookie of e2e-owner.
--rough_speed_calibration adds ROUGH_STREET_CALIBRATION to the run's zones.yaml, so the edge measures speeds and
reports speed histograms; the test videos have no calibration of their own.
"""

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = REPO_ROOT.parent / "server"
RUN_DIR = REPO_ROOT / "test_results" / "server_e2e"
SERVER_PORT = 8077
EDGE_PORT = 9193
POLL_INTERVAL_S = 20
# a window closes 60 s after it ends and goes at the device's next send slot, one slot every 5 min
DELIVERY_STALL_LIMIT_S = 8 * 60
SPEED_BIN_KMH = 5
# the street of cars_6_bike.avi by eye: driving lane ~7 m wide, ~45 m of it in view; speeds come out in the right
# range, not exact
ROUGH_STREET_CALIBRATION = """
perspective_transform:
  corners: [[0.47, 0.26], [0.56, 0.23], [0.93, 0.62], [0.80, 0.78]]
  edge_lengths: {top: 7, left: 45, bottom: 7}
"""

SERVER_QUERY = """
import json
from devices.models import Device
from measurements.models import CountBucket
from reporting.models import SceneSnapshot, ZoneSetActivation
device = Device.objects.get(id={device_id!r})
print(json.dumps({{
    "zone_set_activations": ZoneSetActivation.objects.filter(zone_set__device=device).count(),
    "has_snapshot": SceneSnapshot.objects.filter(device=device).exists(),
    "buckets": [
        {{"zone_name": bucket.zone_name, "start": bucket.start.timestamp(), "observed_s": bucket.observed_s,
          "counts": bucket.counts, "speed_histogram": bucket.speed_histogram,
          "noise_histogram": bucket.noise_histogram}}
        for bucket in CountBucket.objects.filter(device=device).order_by("start", "zone_name")
    ],
}}))
"""

CREATE_PAIRING_CODE = """
from django.contrib.auth.models import User
from devices.pairing_codes import create_pairing_code, format_pairing_code
owner, _ = User.objects.get_or_create(username="e2e-owner", defaults={"first_name": "End", "last_name": "Toend"})
print(format_pairing_code(create_pairing_code(owner, device_name="e2e camera")))
"""

SIGN_IN_OWNER = """
from django.contrib.auth.models import User
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.auth import SESSION_KEY, BACKEND_SESSION_KEY, HASH_SESSION_KEY
owner = User.objects.get(username="e2e-owner")
owner_session = SessionStore()
owner_session[SESSION_KEY] = str(owner.pk)
owner_session[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
owner_session[HASH_SESSION_KEY] = owner.get_session_auth_hash()
owner_session.create()
print(owner_session.session_key)
"""


def run_server_shell(python_code: str) -> str:
    completed_shell = subprocess.run(
        ["uv", "run", "python", "manage.py", "shell", "-c", python_code],
        cwd=SERVER_DIR, capture_output=True, text=True, check=True,
    )
    return completed_shell.stdout.strip().splitlines()[-1]


def wait_for_url(url: str, timeout_s: int = 120) -> None:
    for _ in range(timeout_s):
        try:
            requests.get(url, timeout=2)
            return
        except requests.RequestException:
            time.sleep(1)
    raise TimeoutError(f"{url} did not answer within {timeout_s} s")


def start_server() -> subprocess.Popen:
    subprocess.run(["uv", "run", "python", "manage.py", "migrate", "--no-input"], cwd=SERVER_DIR, check=True,
                   capture_output=True)
    server_log = open(RUN_DIR / "server.log", "w")
    server_process = subprocess.Popen(
        ["uv", "run", "python", "manage.py", "runserver", f"127.0.0.1:{SERVER_PORT}", "--noreload"],
        cwd=SERVER_DIR, stdout=server_log, stderr=subprocess.STDOUT,
    )
    wait_for_url(f"http://127.0.0.1:{SERVER_PORT}/api/v1/health")
    return server_process


def start_edge(video_path: Path, fps_limit: float, has_speed_calibration: bool) -> subprocess.Popen:
    shutil.copy(video_path.with_suffix(".zones.yaml"), RUN_DIR / "zones.yaml")
    if has_speed_calibration:
        with open(RUN_DIR / "zones.yaml", "a") as zones_file:
            zones_file.write(ROUGH_STREET_CALIBRATION)
    edge_log = open(RUN_DIR / "edge.log", "w")
    edge_process = subprocess.Popen(
        [
            str(REPO_ROOT / ".venv" / "bin" / "python"), str(REPO_ROOT / "main.py"),
            "--web_stream", "--web_port", str(EDGE_PORT), "--source", str(video_path), "--loop",
            "--model_path", str(REPO_ROOT / "yolov8n.pt"), "--zone_config", str(RUN_DIR / "zones.yaml"),
            "--audio_device", "-1", "--fps_limit", str(fps_limit),
        ],
        cwd=RUN_DIR, stdout=edge_log, stderr=subprocess.STDOUT, env=os.environ | {"POSTGRES_CONNECTION_STRING": ""},
    )
    wait_for_url(f"http://127.0.0.1:{EDGE_PORT}/api/server_link")
    return edge_process


def pair_edge(pairing_code: str) -> str:
    pair_response = requests.post(
        f"http://127.0.0.1:{EDGE_PORT}/api/server_link",
        json={"pairing_link": f"http://127.0.0.1:{SERVER_PORT}/pair/{pairing_code}"},
        timeout=30,
    )
    pair_response.raise_for_status()
    return pair_response.json()["device_id"]


def count_local_window(window_start: float, zone_name: str) -> dict:
    with sqlite3.connect(RUN_DIR / "traffic_stats.db") as connection:
        event_rows = connection.execute(
            "SELECT event_type, direction, class_name, COUNT(*) FROM traffic_events "
            "WHERE zone_name = ? AND time >= ? AND time < ? GROUP BY event_type, direction, class_name",
            (zone_name, window_start, window_start + 300),
        ).fetchall()
    local_counts: dict = {}
    for event_type, direction, class_name, event_count in event_rows:
        count_key = direction if event_type == "line_cross" else event_type
        local_counts.setdefault(count_key, {})[class_name] = event_count
    return local_counts


def compare_buckets_with_local_events(server_buckets: list[dict]) -> list[str]:
    mismatches = []
    for server_bucket in server_buckets:
        local_counts = count_local_window(server_bucket["start"], server_bucket["zone_name"])
        if local_counts != server_bucket["counts"]:
            mismatches.append(f"{server_bucket['zone_name']} @ {server_bucket['start']}: server "
                              f"{server_bucket['counts']} != local {local_counts}")
    return mismatches


def wait_for_reports(device_id: str, timeout_minutes: float) -> dict:
    deadline = time.time() + timeout_minutes * 60
    while time.time() < deadline:
        server_view = json.loads(run_server_shell(SERVER_QUERY.format(device_id=device_id)))
        print(f"  zone sets {server_view['zone_set_activations']}, snapshot {server_view['has_snapshot']}, "
              f"buckets {len(server_view['buckets'])}", flush=True)
        if server_view["zone_set_activations"] and server_view["has_snapshot"] and server_view["buckets"]:
            return server_view
        time.sleep(POLL_INTERVAL_S)
    raise TimeoutError("no buckets reached the server in time")


def describe_speeds(speed_histogram: dict | None) -> str:
    if not speed_histogram:
        return "no speeds"
    speed_bins: list[int] = []
    for class_histograms in speed_histogram.values():
        for class_bins in class_histograms.values():
            speed_bins.extend([0] * (len(class_bins) - len(speed_bins)))
            for bin_index, vehicle_count in enumerate(class_bins):
                speed_bins[bin_index] += vehicle_count
    measured_count = sum(speed_bins)
    cumulative_count, median_bin = 0, 0
    for median_bin, vehicle_count in enumerate(speed_bins):
        cumulative_count += vehicle_count
        if cumulative_count * 2 >= measured_count:
            break
    return f"{measured_count} speeds, median {median_bin * SPEED_BIN_KMH}-{(median_bin + 1) * SPEED_BIN_KMH} km/h"


def print_new_buckets(server_buckets: list[dict], known_bucket_keys: set) -> int:
    new_bucket_count = 0
    for server_bucket in server_buckets:
        bucket_key = (server_bucket["zone_name"], server_bucket["start"])
        if bucket_key in known_bucket_keys:
            continue
        known_bucket_keys.add(bucket_key)
        new_bucket_count += 1
        window_start = time.strftime("%H:%M", time.localtime(server_bucket["start"]))
        print(f"  bucket {server_bucket['zone_name']} {window_start} observed {server_bucket['observed_s']} s "
              f"{server_bucket['counts']}, {describe_speeds(server_bucket['speed_histogram'])}, "
              f"noise {'yes' if server_bucket['noise_histogram'] else 'no'}", flush=True)
    return new_bucket_count


def soak_delivery(device_id: str, soak_minutes: float, known_bucket_keys: set) -> list[str]:
    deadline = time.time() + soak_minutes * 60
    last_new_bucket_at = time.time()
    while time.time() < deadline:
        time.sleep(POLL_INTERVAL_S)
        server_buckets = json.loads(run_server_shell(SERVER_QUERY.format(device_id=device_id)))["buckets"]
        if print_new_buckets(server_buckets, known_bucket_keys):
            last_new_bucket_at = time.time()
        mismatches = compare_buckets_with_local_events(server_buckets)
        if mismatches:
            return mismatches
        if time.time() - last_new_bucket_at > DELIVERY_STALL_LIMIT_S:
            return [f"delivery stalled: no new bucket for {DELIVERY_STALL_LIMIT_S} s"]
    print(f"soak: {len(known_bucket_keys)} buckets delivered, all equal to the edge's local counts", flush=True)
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", default="test_videos/cars_6_bike.avi")
    parser.add_argument("--timeout_minutes", type=float, default=12)
    parser.add_argument("--soak_minutes", type=float, default=0)
    parser.add_argument("--fps_limit", type=float, default=0, help="replay speed of the video, 0 = unlimited")
    parser.add_argument("--rough_speed_calibration", action="store_true", help="measure and report speeds")
    args = parser.parse_args()
    shutil.rmtree(RUN_DIR, ignore_errors=True)
    RUN_DIR.mkdir(parents=True)
    server_process = start_server()
    edge_process = None
    try:
        pairing_code = run_server_shell(CREATE_PAIRING_CODE)
        edge_process = start_edge(REPO_ROOT / args.video, args.fps_limit, args.rough_speed_calibration)
        device_id = pair_edge(pairing_code)
        print(f"paired as {device_id}, waiting for reports (logs in {RUN_DIR})", flush=True)
        print(f"statistics: http://127.0.0.1:{SERVER_PORT}/d/{device_id}, edge: http://127.0.0.1:{EDGE_PORT}/server",
              flush=True)
        print(f"owner session: sessionid={run_server_shell(SIGN_IN_OWNER)}", flush=True)
        server_view = wait_for_reports(device_id, args.timeout_minutes)
        known_bucket_keys: set = set()
        print_new_buckets(server_view["buckets"], known_bucket_keys)
        mismatches = compare_buckets_with_local_events(server_view["buckets"])
        if args.soak_minutes and not mismatches:
            mismatches = soak_delivery(device_id, args.soak_minutes, known_bucket_keys)
        print("\n".join(mismatches) or "E2E PASSED: server buckets equal the edge's local counts")
        return 1 if mismatches else 0
    finally:
        for process in (edge_process, server_process):
            if process:
                process.terminate()
                process.wait(timeout=20)


if __name__ == "__main__":
    sys.exit(main())
