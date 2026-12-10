"""
Trace the line crossings of a video track by track, to compare detectors and tracker settings
(how to use it with the hand counts: docs/detection_quality.md).

The detector runs once per video and model; its boxes down to 0.05 confidence are cached in
test_results/crossings/<video>/<detector>.detections.json. They are replayed through the app's tracker (ByteTrack with
the app's defaults), movement check and line zones. Zones never store pictures here; nothing outside
test_results/crossings/ is written.

Printed per line: the counted crossings, the side changes ignored because the track was not moving, and the likely
missed crossings: a track ends on one side of the line and a new id starts close by on the other side. Printed for
the whole video: how many tracks the moving objects were split into, their gaps and the detector time per frame.

Usage: uv run python scripts/trace_crossings.py test_videos/car_slow.avi [--model_type yolo --model_path yolov8n.pt]
       [--zones other.zones.yaml] [--conf 0.3] [--images 280-330] [--summary_json summary.json]
"""
import argparse
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import supervision as sv
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from backend.coco_classes import COCO_CLASSES  # noqa: E402
from backend.events.event_manager import SpeedMeasurement  # noqa: E402
from backend.processing import PCConfig, new_tracker  # noqa: E402
from backend.stationary_utils import MovingObjectDetector  # noqa: E402
from backend.zones import LineZoneWrapper  # noqa: E402

CACHED_CONF_THRESHOLD = 0.05
# a new id starting this many frames after another track ended, this close to its last box, is the same object
MAX_FRAMES_BETWEEN_TRACK_PIECES = 30
MAX_DISTANCE_BETWEEN_TRACK_PIECES_IN_BOX_DIAGONALS = 1.5
VEHICLE_CLASS_GROUPS = {"car": "vehicle", "truck": "vehicle", "bus": "vehicle"}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video_path", type=Path)
    parser.add_argument("--zones", type=Path, help="zone config, default <video>.zones.yaml")
    parser.add_argument("--model_type", default="yolo", choices=["yolo", "rfdetr", "ncnn"])
    parser.add_argument("--model_path", default="yolov8n.pt", help="ignored for rfdetr (RF-DETR Nano)")
    parser.add_argument("--conf", type=float, help="detector confidence threshold, default the zone file's or 0.3")
    parser.add_argument("--images", help="frame range like 280-330: save annotated frames")
    parser.add_argument("--summary_json", type=Path, help="also write the summary as JSON")
    return parser.parse_args()


def detector_label(args):
    return "rfdetr-nano" if args.model_type == "rfdetr" else f"{args.model_type}-{Path(args.model_path).stem}"


def detect_all_frames(args, video_path):
    """Per frame a list of [x1, y1, x2, y2, confidence, coco class id]; and the detector's ms per frame."""
    from backend.detectors import new_detector

    detector = new_detector(args.model_type, str((REPO_ROOT / args.model_path).resolve()))
    video_capture = cv2.VideoCapture(str(video_path))
    boxes_by_frame = []
    detection_start_time = time.perf_counter()
    while True:
        is_frame_read, frame = video_capture.read()
        if not is_frame_read:
            break
        image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB) if args.model_type == "rfdetr" else frame
        detections = detector.predict(image, conf_threshold=CACHED_CONF_THRESHOLD)
        boxes_by_frame.append([
            [*(round(float(value), 1) for value in detections.xyxy[i]), round(float(detections.confidence[i]), 4),
             int(detections.class_id[i])]
            for i in range(len(detections))
        ])
        print(f"\rdetecting frame {len(boxes_by_frame)}", end="", file=sys.stderr)
    print(file=sys.stderr)
    ms_per_frame = (time.perf_counter() - detection_start_time) * 1000 / max(len(boxes_by_frame), 1)
    return boxes_by_frame, round(ms_per_frame, 1)


def load_or_detect(args, video_path, output_dir):
    cache_path = output_dir / f"{detector_label(args)}.detections.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    boxes_by_frame, ms_per_frame = detect_all_frames(args, video_path)
    detection_cache = {"ms_per_frame": ms_per_frame, "boxes_by_frame": boxes_by_frame}
    cache_path.write_text(json.dumps(detection_cache))
    return detection_cache


def detections_above(boxes, conf_threshold):
    kept_boxes = [box for box in boxes if box[4] >= conf_threshold]
    if not kept_boxes:
        return sv.Detections.empty()
    box_array = np.array(kept_boxes, dtype=float)
    return sv.Detections(xyxy=box_array[:, :4], confidence=box_array[:, 4], class_id=box_array[:, 5].astype(int))


class ZoneManagerWithoutSpeed:
    def get_speed_measurement(self, tracker_id, frame_width, frame_height):
        return SpeedMeasurement()

    def get_track_data(self, tracker_id):
        return None


class CrossingRecorder:
    def __init__(self):
        self.frame_number = 0
        self.crossings = []

    def queue_event(self, event):
        self.crossings.append({"frame": self.frame_number, "zone": event.zone_name, "tid": event.tracker_id,
                               "class": event.class_name, "direction": event.direction})


def load_line_zones(zone_config_path):
    zone_config = yaml.safe_load(zone_config_path.read_text())
    line_zones = []
    for zone in zone_config.get("zones", []):
        if zone["type"] != "line":
            continue
        line_zone = LineZoneWrapper(zone["name"], tuple(zone["geometry"][0]), tuple(zone["geometry"][1]),
                                    zone.get("trigger_classes"), store_picture=False)
        line_zone.zone_manager = ZoneManagerWithoutSpeed()
        line_zones.append(line_zone)
    return line_zones, zone_config.get("detection_settings", {}).get("conf_threshold")


def replay_tracking(boxes_by_frame, line_zones, conf_threshold, frame_size):
    """Track points per tracker id: frame, box, confidence, class, is_moving; and the counted crossings."""
    config = PCConfig(conf_thresh=conf_threshold)
    tracker = new_tracker(config, fps=30)
    moving_detector = MovingObjectDetector(history_length=config.moving_history_length)
    crossing_recorder = CrossingRecorder()
    blank_frame = np.zeros((frame_size[1], frame_size[0], 3), dtype=np.uint8)
    track_points = defaultdict(list)
    for frame_number, boxes in enumerate(boxes_by_frame, start=1):
        crossing_recorder.frame_number = frame_number
        tracked_detections = tracker.update_with_detections(detections_above(boxes, conf_threshold))
        moving_detector.update(tracked_detections)
        tracker_ids = [] if tracked_detections.tracker_id is None else [int(i) for i in tracked_detections.tracker_id]
        moving_tracker_ids = {tracker_id for tracker_id in tracker_ids if moving_detector.is_moving(
            tracker_id, min_displacement=config.movement_displacement_threshold)}
        for line_zone in line_zones:
            line_zone.update(tracked_detections, crossing_recorder, original_frame=blank_frame,
                             moving_tracker_ids=moving_tracker_ids)
        for i, tracker_id in enumerate(tracker_ids):
            track_points[tracker_id].append({
                "frame": frame_number, "box": [float(v) for v in tracked_detections.xyxy[i]],
                "conf": float(tracked_detections.confidence[i]),
                "class": COCO_CLASSES.get(int(tracked_detections.class_id[i]), "unknown"),
                "is_moving": tracker_id in moving_tracker_ids,
            })
    return track_points, crossing_recorder.crossings


def box_center(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def box_diagonal(box):
    return math.hypot(box[2] - box[0], box[3] - box[1])


def line_in_pixels(line_zone, frame_size):
    (start_x, start_y), (end_x, end_y) = line_zone.geometry_normalized.coords
    return (start_x * frame_size[0], start_y * frame_size[1]), (end_x * frame_size[0], end_y * frame_size[1])


def side_of_line(point, line):
    """Signed distance in pixels; the sign tells the side."""
    (start_x, start_y), (end_x, end_y) = line
    line_length = math.hypot(end_x - start_x, end_y - start_y)
    return ((end_x - start_x) * (point[1] - start_y) - (end_y - start_y) * (point[0] - start_x)) / line_length


def is_along_segment(point, line):
    (start_x, start_y), (end_x, end_y) = line
    segment_x, segment_y = end_x - start_x, end_y - start_y
    position = ((point[0] - start_x) * segment_x + (point[1] - start_y) * segment_y) / (segment_x ** 2 + segment_y ** 2)
    return 0 <= position <= 1


def class_group(class_name):
    return VEHICLE_CLASS_GROUPS.get(class_name, class_name)


def find_track_pieces(track_points, last_frame_number):
    """(ended track id, following track id) pairs: the same object most likely got a new id."""
    track_piece_pairs = []
    claimed_follower_ids = set()
    for ended_id, ended_points in track_points.items():
        last_point = ended_points[-1]
        if last_point["frame"] >= last_frame_number:
            continue
        candidates = []
        for follower_id, follower_points in track_points.items():
            first_point = follower_points[0]
            frames_between = first_point["frame"] - last_point["frame"]
            if follower_id == ended_id or follower_id in claimed_follower_ids:
                continue
            if not -2 <= frames_between <= MAX_FRAMES_BETWEEN_TRACK_PIECES:
                continue
            if class_group(first_point["class"]) != class_group(last_point["class"]):
                continue
            distance = math.dist(box_center(last_point["box"]), box_center(first_point["box"]))
            if distance <= MAX_DISTANCE_BETWEEN_TRACK_PIECES_IN_BOX_DIAGONALS * box_diagonal(last_point["box"]):
                candidates.append((distance, follower_id))
        if candidates:
            follower_id = min(candidates)[1]
            claimed_follower_ids.add(follower_id)
            track_piece_pairs.append((ended_id, follower_id))
    return track_piece_pairs


def is_moving_track(points):
    return any(point["is_moving"] for point in points)


def ignored_side_changes(points, line):
    """Frames where the center changed side while the track was not moving (parked cars wobbling)."""
    sides = [side_of_line(box_center(point["box"]), line) > 0 for point in points]
    return [points[i]["frame"] for i in range(1, len(points))
            if sides[i] != sides[i - 1] and not points[i]["is_moving"]
            and is_along_segment(box_center(points[i]["box"]), line)]


def missed_crossings(track_points, track_piece_pairs, crossed_ids, line):
    missed = []
    for ended_id, follower_id in track_piece_pairs:
        if ended_id in crossed_ids or follower_id in crossed_ids:
            continue
        if not (is_moving_track(track_points[ended_id]) or is_moving_track(track_points[follower_id])):
            continue
        end_center = box_center(track_points[ended_id][-1]["box"])
        start_center = box_center(track_points[follower_id][0]["box"])
        if (side_of_line(end_center, line) > 0) != (side_of_line(start_center, line) > 0) and (
                is_along_segment(end_center, line) or is_along_segment(start_center, line)):
            missed.append({"ended_tid": ended_id, "ended_frame": track_points[ended_id][-1]["frame"],
                           "following_tid": follower_id, "following_frame": track_points[follower_id][0]["frame"],
                           "class": track_points[ended_id][-1]["class"]})
    return missed


def moving_track_quality(track_points, track_piece_pairs):
    moving_ids = {tracker_id for tracker_id, points in track_points.items() if is_moving_track(points)}
    gap_frames = sum(points[-1]["frame"] - points[0]["frame"] + 1 - len(points)
                     for tracker_id, points in track_points.items() if tracker_id in moving_ids)
    id_switches = sum(1 for ended_id, follower_id in track_piece_pairs
                      if ended_id in moving_ids or follower_id in moving_ids)
    track_lengths = [len(track_points[tracker_id]) for tracker_id in moving_ids]
    return {
        "moving_tracks": len(moving_ids),
        "moving_track_mean_frames": round(sum(track_lengths) / len(track_lengths), 1) if track_lengths else 0,
        "moving_track_gap_frames": gap_frames,
        "moving_id_switches": id_switches,
    }


def save_annotated_frames(video_path, frame_range, track_points, boxes_by_frame, line_zones, conf_threshold,
                          frame_size, image_dir):
    first_frame, last_frame = (int(frame_number) for frame_number in frame_range.split("-"))
    image_dir.mkdir(parents=True, exist_ok=True)
    tracked_by_frame = defaultdict(list)
    for tracker_id, points in track_points.items():
        for point in points:
            tracked_by_frame[point["frame"]].append((tracker_id, point))
    video_capture = cv2.VideoCapture(str(video_path))
    video_capture.set(cv2.CAP_PROP_POS_FRAMES, first_frame - 1)
    for frame_number in range(first_frame, last_frame + 1):
        is_frame_read, frame = video_capture.read()
        if not is_frame_read:
            break
        for line_zone in line_zones:
            line_start, line_end = line_in_pixels(line_zone, frame_size)
            cv2.line(frame, tuple(map(int, line_start)), tuple(map(int, line_end)), (0, 255, 255), 2)
        for box in boxes_by_frame[frame_number - 1]:
            if box[4] < conf_threshold:
                cv2.rectangle(frame, (int(box[0]), int(box[1])), (int(box[2]), int(box[3])), (0, 0, 255), 1)
        for tracker_id, point in tracked_by_frame[frame_number]:
            box_color = (0, 255, 0) if point["is_moving"] else (160, 160, 160)
            x1, y1, x2, y2 = map(int, point["box"])
            cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
            cv2.putText(frame, f"T{tracker_id} {point['conf']:.2f}", (x1, y1 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        box_color, 2)
        cv2.putText(frame, f"frame {frame_number}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.imwrite(str(image_dir / f"f{frame_number:04d}.jpg"), frame)


def main():
    args = parse_args()
    video_path = args.video_path.resolve()
    zone_config_path = args.zones or video_path.with_suffix(".zones.yaml")
    output_dir = REPO_ROOT / "test_results" / "crossings" / video_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    video_capture = cv2.VideoCapture(str(video_path))
    frame_size = (int(video_capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(video_capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    line_zones, zone_conf_threshold = load_line_zones(zone_config_path)
    conf_threshold = args.conf or zone_conf_threshold or PCConfig.conf_thresh
    detection_cache = load_or_detect(args, video_path, output_dir)
    boxes_by_frame = detection_cache["boxes_by_frame"]
    track_points, crossings = replay_tracking(boxes_by_frame, line_zones, conf_threshold, frame_size)
    track_piece_pairs = find_track_pieces(track_points, len(boxes_by_frame))

    summary = {"video": video_path.name, "detector": detector_label(args), "conf": conf_threshold,
               "frames": len(boxes_by_frame), "detector_ms_per_frame": detection_cache["ms_per_frame"],
               **moving_track_quality(track_points, track_piece_pairs), "lines": {}}
    for line_zone in line_zones:
        line = line_in_pixels(line_zone, frame_size)
        line_crossings = [crossing for crossing in crossings if crossing["zone"] == line_zone.name]
        crossed_ids = {crossing["tid"] for crossing in line_crossings}
        summary["lines"][line_zone.name] = {
            "crossings": line_crossings,
            "missed_crossings": missed_crossings(track_points, track_piece_pairs, crossed_ids, line),
            "ignored_side_changes": {f"T{tracker_id}": f"{len(frames)} from frame {frames[0]}"
                                     for tracker_id, points in track_points.items()
                                     if (frames := ignored_side_changes(points, line))},
        }

    print(yaml.safe_dump(summary, sort_keys=False), end="")
    if args.summary_json:
        args.summary_json.write_text(json.dumps(summary, indent=2))
    if args.images:
        image_dir = output_dir / f"{detector_label(args)}-frames"
        save_annotated_frames(video_path, args.images, track_points, boxes_by_frame, line_zones, conf_threshold,
                              frame_size, image_dir)
        print(f"annotated frames: {image_dir.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
