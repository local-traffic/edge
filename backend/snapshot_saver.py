"""
Snapshot saver with metadata for traffic detection events.

Saves JPEG snapshots with accompanying YAML metadata files containing
class, speed, bounding box, trajectory history, and event information.
"""
import glob
import os
import shutil
import threading
import cv2
import yaml
import numpy as np
import datetime
import urllib.parse
from typing import Optional, List, Dict

from .coco_classes import COCO_CLASSES
from .events.event_manager import SpeedMeasurement


def convert_numpy_to_python(obj):
    """
    Recursively convert NumPy types to native Python types for YAML serialization.
    """
    if isinstance(obj, dict):
        return {k: convert_numpy_to_python(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_to_python(item) for item in obj]
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, np.bool_):
        return bool(obj)
    return obj


THUMBNAIL_WIDTH = 80
SNAPSHOT_BASE_DIR = "snapshots"
DEFAULT_MAX_STORED_DETECTIONS = 3000
FREE_SPACE_SHARE_FOR_DETECTIONS = 0.5
MAX_STORED_TRAJECTORY_POINTS = 1000
# the processing loop saves and completes detections while web requests delete them
detection_files_lock = threading.Lock()


def get_snapshot_directory(timestamp: float, zone_name: str, base_dir: str = SNAPSHOT_BASE_DIR) -> str:
    dt = datetime.datetime.fromtimestamp(timestamp)
    safe_zone = urllib.parse.quote(zone_name, safe='')

    return os.path.join(
        base_dir,
        f"{dt.year}{dt.month:02d}{dt.day:02d}-{safe_zone}"
    )


def generate_filename_base(timestamp: float, class_name: str, event_type: str) -> str:
    """Generate base filename: HHMMSS,key=value,key=value"""
    dt = datetime.datetime.fromtimestamp(timestamp)
    return f"{dt.strftime('%H%M%S.%f')},class={class_name},event-type={event_type}"


def stored_detection_id(metadata_path: str) -> str:
    """Day-zone directory and time of a stored detection, e.g. 20261103-Main/134736.224041; stays the same while
    older detections are deleted, unlike its index in the listing."""
    return f"{os.path.basename(os.path.dirname(metadata_path))}/{os.path.basename(metadata_path).split(',', 1)[0]}"


def create_thumbnail(frame, width: int = THUMBNAIL_WIDTH):
    """Create a resized thumbnail maintaining aspect ratio."""
    h, w = frame.shape[:2]
    height = int(h * width / w)
    return cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)


def trajectory_point_for_yaml(point: Dict) -> Dict:
    return {
        'x': round(point['x'], 1), 'y': round(point['y'], 1), 't': round(point['time'], 3),
        'box': [round(coordinate, 1) for coordinate in point['bbox']],
        'class': COCO_CLASSES.get(point['class_id'], f"class_{point['class_id']}"),
        'conf': round(point['confidence'], 2),
    }


def trajectory_metadata(trajectory_points: List[Dict], track_start_time: Optional[float]) -> Dict:
    stored_points = trajectory_points
    if len(trajectory_points) > MAX_STORED_TRAJECTORY_POINTS:
        stored_points = [trajectory_points[int(index)]
                         for index in np.linspace(0, len(trajectory_points) - 1, MAX_STORED_TRAJECTORY_POINTS)]
    last_time = trajectory_points[-1]['time']
    trajectory = {
        'point_count': len(stored_points),
        'points': [trajectory_point_for_yaml(point) for point in stored_points],
        'end_time': datetime.datetime.fromtimestamp(last_time).isoformat(),
    }
    if track_start_time:
        trajectory['start_time'] = datetime.datetime.fromtimestamp(track_start_time).isoformat()
        trajectory['duration_s'] = round(last_time - track_start_time, 3)
    return trajectory


def complete_snapshot_trajectory(metadata_path: str, trajectory_points: List[Dict], track_start_time: float):
    """Replace the trajectory up to the event with the whole track; the detection may be deleted meanwhile."""
    with detection_files_lock:
        if not os.path.isfile(metadata_path):
            return
        with open(metadata_path) as metadata_file:
            metadata = yaml.safe_load(metadata_file)
        metadata['trajectory'] = {**trajectory_metadata(trajectory_points, track_start_time), 'is_complete': True}
        # written aside and renamed, so the web UI never reads a half-written file
        with open(f"{metadata_path}.tmp", 'w') as metadata_file:
            yaml.dump(convert_numpy_to_python(metadata), metadata_file,
                      default_flow_style=False, sort_keys=False, allow_unicode=True)
        os.replace(f"{metadata_path}.tmp", metadata_path)


def save_snapshot_with_metadata(
    frame,
    timestamp: float,
    zone_name: str,
    event_type: str,
    tracker_id: int,
    class_id: int,
    class_name: str,
    confidence: float,
    bounding_box: List[float],
    direction: Optional[str] = None,
    speed_measurement: Optional[SpeedMeasurement] = None,
    trajectory_points: Optional[List[Dict[str, float]]] = None,
    track_start_time: Optional[float] = None,
    base_dir: str = SNAPSHOT_BASE_DIR
) -> Optional[str]:
    """
    Save snapshot with thumbnail and YAML metadata.

    Args:
        frame: OpenCV image (BGR format)
        timestamp: Unix timestamp of event
        zone_name: Name of the zone where event occurred
        event_type: line_cross, zone_enter, or zone_exit
        tracker_id: Object tracking ID
        class_id: COCO class ID
        class_name: Human-readable class name
        confidence: Detection confidence (0-1)
        bounding_box: [x1, y1, x2, y2] in pixels
        direction: "in" or "out" for line crossings
        speed_measurement: Speed data if available
        trajectory_points: List of {x, y, time} dicts
        track_start_time: Unix timestamp when track started
        base_dir: Base directory for snapshots

    Returns:
        Path to saved YAML metadata file, or None if save failed
    """
    if frame is None:
        return None

    directory = get_snapshot_directory(timestamp, zone_name, base_dir)

    filename_base = generate_filename_base(timestamp, class_name, event_type)

    image_filename = f"{filename_base}.jpg"
    thumb_filename = f"{filename_base}_thumb.jpg"
    meta_filename = f"{filename_base}.yaml"

    image_path = os.path.join(directory, image_filename)
    thumb_path = os.path.join(directory, thumb_filename)
    meta_path = os.path.join(directory, meta_filename)

    thumbnail = create_thumbnail(frame)

    # Build metadata
    dt = datetime.datetime.fromtimestamp(timestamp)
    frame_height, frame_width = frame.shape[:2]

    metadata = {
        'image_file': image_filename,
        'thumbnail_file': thumb_filename,
        'event': {
            'type': event_type,
            'zone_name': zone_name,
            'timestamp': dt.isoformat(),
            'timestamp_unix': timestamp,
        },
        'object': {
            'class_id': class_id,
            'class_name': class_name,
            'confidence': round(confidence, 4),
            'tracker_id': tracker_id,
            'bounding_box': [round(x, 1) for x in bounding_box],
        },
        'frame': {
            'width': frame_width,
            'height': frame_height,
        }
    }

    if direction:
        metadata['event']['direction'] = direction

    # Add speed data if available
    if speed_measurement and speed_measurement.is_valid:
        metadata['speed'] = {
            'current_ms': round(speed_measurement.speed_ms, 2),
            'avg_ms': round(speed_measurement.avg_speed_ms, 2),
            'max_ms': round(speed_measurement.max_speed_ms, 2),
            'min_ms': round(speed_measurement.min_speed_ms, 2),
            'distance_m': round(speed_measurement.track_distance_m, 2),
            'duration_s': round(speed_measurement.track_duration_s, 2),
            'error_pct': round(speed_measurement.speed_error_pct, 1),
            'is_valid': speed_measurement.is_valid,
        }
    elif speed_measurement:
        metadata['speed'] = {
            'is_valid': False,
            'comment': speed_measurement.comment,
        }

    if trajectory_points:
        metadata['trajectory'] = trajectory_metadata(trajectory_points, track_start_time)

    # all files at once, so a web request deleting old detections never empties the directory in between
    with detection_files_lock:
        os.makedirs(directory, exist_ok=True)
        cv2.imwrite(image_path, frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        cv2.imwrite(thumb_path, thumbnail, [cv2.IMWRITE_JPEG_QUALITY, 85])
        # NumPy types converted to native Python for YAML
        with open(meta_path, 'w') as f:
            yaml.dump(convert_numpy_to_python(metadata), f, default_flow_style=False, sort_keys=False, allow_unicode=True)

    return meta_path


def detection_time_sort_key(metadata_path: str):
    """Day from the directory YYYYMMDD-zone, then time from the filename HHMMSS.micro,..."""
    return os.path.basename(os.path.dirname(metadata_path)).split("-", 1)[0], os.path.basename(metadata_path)


def list_detection_metadata_paths(base_dir: str = SNAPSHOT_BASE_DIR) -> List[str]:
    """Metadata files of stored detections, oldest first."""
    return sorted(glob.glob(os.path.join(base_dir, "*", "*.yaml")), key=detection_time_sort_key)


def detection_file_paths(metadata_path: str) -> List[str]:
    filename_base = metadata_path[:-len(".yaml")]
    return [metadata_path, f"{filename_base}.jpg", f"{filename_base}_thumb.jpg"]


def detection_size_bytes(metadata_path: str) -> int:
    return sum(os.path.getsize(path) for path in detection_file_paths(metadata_path) if os.path.exists(path))


def describe_detection_storage(max_stored_detections: int, base_dir: str = SNAPSHOT_BASE_DIR) -> dict:
    return summarize_detection_storage(list_detection_metadata_paths(base_dir), max_stored_detections, base_dir)


def summarize_detection_storage(metadata_paths: List[str], max_stored_detections: int, base_dir: str) -> dict:
    """How many detections are kept: the setting, capped by what fits in half of the space free for them.

    The space free for detections is the free disk space plus what they already use, estimated with the
    size of the newest detection, so the cap follows the current resolution and JPEG quality.
    """
    free_bytes = shutil.disk_usage(base_dir if os.path.isdir(base_dir) else ".").free
    newest_detection_bytes = detection_size_bytes(metadata_paths[-1]) if metadata_paths else 0
    detections_fitting_in_free_space_share = None
    effective_max_stored_detections = max_stored_detections
    if newest_detection_bytes:
        space_for_detections_bytes = free_bytes + newest_detection_bytes * len(metadata_paths)
        detections_fitting_in_free_space_share = int(
            space_for_detections_bytes * FREE_SPACE_SHARE_FOR_DETECTIONS // newest_detection_bytes)
        effective_max_stored_detections = min(max_stored_detections, detections_fitting_in_free_space_share)
    return {
        "max_stored_detections": max_stored_detections,
        "stored_detections": len(metadata_paths),
        "free_bytes": free_bytes,
        "newest_detection_bytes": newest_detection_bytes,
        "detections_fitting_in_free_space_share": detections_fitting_in_free_space_share,
        "effective_max_stored_detections": effective_max_stored_detections,
    }


def delete_oldest_detections(max_stored_detections: int, base_dir: str = SNAPSHOT_BASE_DIR) -> int:
    """Delete the oldest detections beyond the effective limit and directories left empty; returns how many."""
    with detection_files_lock:
        metadata_paths = list_detection_metadata_paths(base_dir)
        effective_max = summarize_detection_storage(
            metadata_paths, max_stored_detections, base_dir)["effective_max_stored_detections"]
        outdated_metadata_paths = metadata_paths[:max(0, len(metadata_paths) - effective_max)]
        for metadata_path in outdated_metadata_paths:
            for path in detection_file_paths(metadata_path):
                if os.path.exists(path):
                    os.remove(path)
            day_directory = os.path.dirname(metadata_path)
            if not os.listdir(day_directory):
                os.rmdir(day_directory)
        return len(outdated_metadata_paths)
