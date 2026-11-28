"""
Run a video through the pipeline headless, print per-zone counts and compare them with the hand-counted
<name>.expected.yaml next to the video. Runs in test_results/runs/<video>-<time>/ so the real traffic_stats.db
and snapshots/ stay untouched. Exit code 1 when counts do not match.

Usage: uv run python scripts/count_video.py test_videos/cars_2.avi [--model_type hailo --model_path yolov8n.hef]
       [--zones other.zones.yaml] [--max_frames 300]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from backend.events.zone_count_report import find_count_mismatches  # noqa: E402


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video_path", type=Path)
    parser.add_argument("--zones", type=Path, help="zone config, default <video>.zones.yaml")
    parser.add_argument("--model_type", default="yolo")
    parser.add_argument("--model_path", default="yolov8n.pt")
    parser.add_argument("--max_frames", type=int, default=0)
    return parser.parse_args()


def run_main_headless(args, video_path, run_dir):
    main_command = [
        sys.executable, str(REPO_ROOT / "main.py"),
        "--source", str(video_path),
        "--zone_config", str(run_dir / "zones.yaml"),
        "--model_type", args.model_type,
        "--model_path", str((REPO_ROOT / args.model_path).resolve()),
        "--audio_device", "-1",
        "--max_frames", str(args.max_frames),
        "--report_json", str(run_dir / "report.json"),
        "--no_server_reporting",
    ]
    with open(run_dir / "run.log", "w") as run_log:
        subprocess.run(main_command, cwd=run_dir, stdout=run_log, stderr=subprocess.STDOUT, check=True,
                       env={**os.environ, "POSTGRES_CONNECTION_STRING": ""})


def main():
    args = parse_args()
    video_path = args.video_path.resolve()
    zone_config_path = args.zones or video_path.with_suffix(".zones.yaml")
    run_dir = REPO_ROOT / "test_results" / "runs" / f"{video_path.stem}-{time.strftime('%Y%m%d-%H%M%S')}"
    run_dir.mkdir(parents=True)
    shutil.copy(zone_config_path, run_dir / "zones.yaml")

    run_main_headless(args, video_path, run_dir)
    run_report = json.loads((run_dir / "report.json").read_text())

    print(f"run dir: {run_dir.relative_to(REPO_ROOT)}")
    print(f"frames {run_report['frames']}, frame errors {run_report['frame_errors']}, {run_report['fps']} fps")
    print(yaml.safe_dump({"zones": run_report["zones"]}, sort_keys=True), end="")

    expected_counts_path = video_path.with_suffix(".expected.yaml")
    if args.zones or args.max_frames or not expected_counts_path.exists():
        print("no comparison (no expected file, custom zones or --max_frames)")
        return
    expected = yaml.safe_load(expected_counts_path.read_text())
    mismatches = find_count_mismatches(run_report["zones"], expected["zones"], expected.get("tolerance", 0))
    print("counts match expected" if not mismatches else "MISMATCH\n" + "\n".join(mismatches))
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
