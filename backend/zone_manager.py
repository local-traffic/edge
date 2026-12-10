import logging
import threading

import cv2
import numpy as np
import supervision as sv
from typing import List, Tuple, Optional, Dict, Set

# Shapely imports for geometry operations

from .zones import ZoneWrapper, LineZoneWrapper, PolygonZoneWrapper
from .events.event_manager import EventManager, SpeedMeasurement
from .app_config import save_yaml_config
from .snapshot_saver import DEFAULT_MAX_STORED_DETECTIONS, complete_snapshot_trajectory
from .speed_calculator import SpeedCalculator

# The device's own limit, well below the server's 100 zones per zone set (RPT-ZON-1).
MAX_ZONES_PER_DEVICE = 20
# The server's limits for one zone (RPT-ZON-1); a zone over them would make every report of its zone set rejected.
MAX_POINTS_PER_ZONE = 100
MAX_ZONE_NAME_LENGTH = 100

logger = logging.getLogger(__name__)


class ZoneRejected(ValueError):
    """The device does not accept this zone configuration; the message says why."""


class ZoneConflict(ZoneRejected):
    """The zone is valid on its own but not next to the device's other zones (used name, device full)."""


class ZoneNotFound(LookupError):
    pass


def check_zone_geometry(zone_cfg: dict) -> None:
    name = zone_cfg['name']
    zone_type = zone_cfg.get('type')
    if zone_type not in ('line', 'polygon'):
        raise ZoneRejected(f"Unknown zone type '{zone_type}' for '{name}'")
    geometry = zone_cfg.get('geometry')
    if not isinstance(geometry, list) or not all(is_normalized_point(point) for point in geometry):
        raise ZoneRejected(f"Zone '{name}' geometry must be a list of [x, y] points with 0 <= x, y <= 1")
    if zone_type == 'line' and len(geometry) != 2:
        raise ZoneRejected(f"Line zone '{name}' must have exactly 2 points")
    if zone_type == 'polygon' and not 3 <= len(geometry) <= MAX_POINTS_PER_ZONE:
        raise ZoneRejected(f"Polygon zone '{name}' must have 3 to {MAX_POINTS_PER_ZONE} points")


def is_normalized_point(point) -> bool:
    return (
        isinstance(point, (list, tuple)) and len(point) == 2
        and all(isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1 for value in point)
    )


class ZoneManager:
    def __init__(self, event_manager: EventManager, track_manager, config_data: dict, config_path: str, video_source=None):
        self.event_manager = event_manager
        self.zones: List[ZoneWrapper] = []
        self.video_source = video_source
        self.track_manager = track_manager
        self.config_path = config_path

        self.camera_settings = config_data.get('camera_settings', {})
        self.perspective_transform = config_data.get('perspective_transform', {})
        self.detection_settings = config_data.get('detection_settings', {})
        self.noise_measurement = config_data.get('noise_measurement', {})
        # metadata files of stored detections whose track is still running, completed when it ends
        self.snapshot_paths_of_active_tracks: Dict[int, List[str]] = {}
        self.track_manager.speed_calculator = SpeedCalculator(self.transform_point_to_world)

        if self.video_source and hasattr(self.video_source, 'set_af_window'):
            af_window = self.camera_settings.get('af_window')
            if af_window:
                print(f"Applying saved AfWindow: {af_window}")
                self.video_source.set_af_window(tuple(af_window))

        # Zone changes come from web requests on several threads; check and change under one lock.
        self._zones_lock = threading.RLock()
        for zone_cfg in config_data.get('zones', []):
            try:
                self.add_zone(zone_cfg, save=False)
            except ZoneRejected as zone_rejection:
                logger.warning("Skipping zone of %s, the next save drops it: %s", config_path, zone_rejection)

    def get_speed_measurement(
        self,
        tracker_id: int,
        frame_width: int,
        frame_height: int
    ) -> SpeedMeasurement:
        """Get speed measurement for a tracker."""
        if not self.perspective_transform:
            return SpeedMeasurement(is_valid=False, comment='no perspective calibration')

        track = self.track_manager.get_track_with_speed(
            tracker_id, frame_width, frame_height
        )
        if not track or 'speed' not in track:
            return SpeedMeasurement(is_valid=False, comment='track not found')

        return track['speed']

    def get_track_data(self, tracker_id: int) -> Optional[Dict]:
        """
        Get track data including trajectory points for snapshot metadata.

        Returns dict with 'points' (trajectory) and 'start_time', or None if not found.
        """
        track = self.track_manager.active_tracks.get(tracker_id)
        if track:
            return {
                'points': track.get('points', []),
                'start_time': track.get('start_time'),
            }
        return None

    def complete_snapshot_trajectories(self, track: Dict) -> None:
        for metadata_path in self.snapshot_paths_of_active_tracks.pop(track['id'], []):
            complete_snapshot_trajectory(metadata_path, track['points'], track['start_time'])

    def check_zone_config(self, zone_cfg: dict, replacing: Optional[ZoneWrapper] = None) -> None:
        """Raise ZoneRejected unless the device accepts zone_cfg next to its other zones.

        replacing is the zone an update changes; it counts neither against the limit nor as a used name.
        """
        self._check_zone_name(zone_cfg.get('name'), replacing)
        if replacing is None and len(self.zones) >= MAX_ZONES_PER_DEVICE:
            raise ZoneConflict(f"At most {MAX_ZONES_PER_DEVICE} zones per device")
        check_zone_geometry(zone_cfg)

    def _check_zone_name(self, name, replacing: Optional[ZoneWrapper]) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ZoneRejected("Zone name must not be empty")
        if len(name) > MAX_ZONE_NAME_LENGTH:
            raise ZoneRejected(f"Zone name must be at most {MAX_ZONE_NAME_LENGTH} characters")
        if any(zone.name == name for zone in self.zones if zone is not replacing):
            raise ZoneConflict("Zone with this name already exists")

    def _build_zone(self, zone_cfg: dict) -> ZoneWrapper:
        name = zone_cfg['name']
        coords = zone_cfg['geometry']
        trigger_classes = zone_cfg.get('trigger_classes')
        store_picture = zone_cfg.get('store_picture', False)
        z_id = zone_cfg.get('id')
        if zone_cfg['type'] == 'line':
            zone = LineZoneWrapper(name, coords[0], coords[1], trigger_classes, store_picture, z_id)
        else:
            zone = PolygonZoneWrapper(name, coords, trigger_classes, store_picture, z_id)
        zone.zone_manager = self
        return zone

    def _find_zone(self, identifier) -> Optional[ZoneWrapper]:
        # By ID first, then by name
        for z in self.zones:
            if str(z.id) == str(identifier):
                return z
        for z in self.zones:
            if z.name == identifier:
                return z
        return None

    def add_zone(self, zone_cfg, save=True):
        """Add a zone. Raises ZoneRejected (ZoneConflict for a used name or a full device) and then adds nothing."""
        with self._zones_lock:
            self.check_zone_config(zone_cfg)
            self.zones.append(self._build_zone(zone_cfg))
            if save:
                self.save_config()

    def delete_zone(self, name):
        with self._zones_lock:
            if not any(z.name == name for z in self.zones):
                raise ZoneNotFound(f"Zone '{name}' not found")
            self.zones = [z for z in self.zones if z.name != name]
            self.save_config()

    def update_zone(self, identifier, zone_config):
        """Change a zone by ID or name; fields left out of zone_config stay as they are.

        Raises ZoneNotFound, or ZoneRejected and then changes nothing.
        """
        with self._zones_lock:
            target_zone = self._find_zone(identifier)
            if target_zone is None:
                raise ZoneNotFound(f"Zone '{identifier}' not found")
            new_config = target_zone.to_dict() | zone_config
            self.check_zone_config(new_config, replacing=target_zone)

            if target_zone.to_dict()['type'] == new_config['type']:
                target_zone.name = new_config['name']
                target_zone.trigger_classes = new_config['trigger_classes']
                target_zone.store_picture = new_config['store_picture']
                if 'geometry' in zone_config:
                    target_zone.update_geometry(zone_config['geometry'])
            else:
                # Type changed, recreate in the same place
                self.zones[self.zones.index(target_zone)] = self._build_zone(new_config)
            self.save_config()

    def get_zones_config(self):
        return [z.to_dict() for z in self.zones]

    def save_config(self):
        data = {'zones': self.get_zones_config()}

        if self.camera_settings:
            data['camera_settings'] = self.camera_settings

        if self.perspective_transform:
            data['perspective_transform'] = self.perspective_transform

        if self.detection_settings:
            data['detection_settings'] = self.detection_settings

        if self.noise_measurement:
            data['noise_measurement'] = self.noise_measurement

        save_yaml_config(self.config_path, data)

    def get_camera_settings(self) -> dict:
        """Get current camera settings."""
        settings = self.camera_settings.copy()

        # Add runtime info if available
        if self.video_source and hasattr(self.video_source, 'get_af_window'):
            settings['current_af_window'] = self.video_source.get_af_window()

        return settings

    def update_camera_settings(self, settings: dict) -> bool:
        """Update camera settings and apply to camera."""
        try:
            # Update in-memory settings
            self.camera_settings = settings

            # Apply to camera if PiCamera
            if self.video_source and hasattr(self.video_source, 'set_af_window'):
                af_window = settings.get('af_window')
                if af_window:
                    success = self.video_source.set_af_window(tuple(af_window))
                    if not success:
                        return False
                else:
                    # Reset to default autofocus
                    self.video_source.reset_af_window()

            # Save to file
            self.save_config()
            return True
        except Exception as e:
            print(f"Error updating camera settings: {e}")
            import traceback
            traceback.print_exc()
            return False

    def get_detection_settings(self) -> dict:
        """Get current detection settings (threshold etc)."""
        return self.detection_settings.copy()

    def update_detection_settings(self, settings: dict) -> bool:
        """Update detection settings and persist to config file."""
        try:
            self.detection_settings.update(settings)
            self.save_config()
            return True
        except Exception as e:
            print(f"Error updating detection settings: {e}")
            return False

    @property
    def max_stored_detections(self) -> int:
        return self.detection_settings.get('max_stored_detections', DEFAULT_MAX_STORED_DETECTIONS)

    def update_noise_measurement(self, settings: dict) -> bool:
        try:
            self.noise_measurement.update(settings)
            self.save_config()
            return True
        except Exception as e:
            print(f"Error updating noise measurement settings: {e}")
            return False

    def update(
        self,
        detections: sv.Detections,
        original_frame: Optional[np.ndarray] = None,
        moving_tracker_ids: Optional[Set[int]] = None,
    ):
        for zone in self.zones:
            zone.update(detections, self.event_manager, original_frame, moving_tracker_ids)

    def annotate(self, frame: np.ndarray) -> np.ndarray:
        for zone in self.zones:
            frame = zone.annotate(frame)
        return frame

    def get_perspective_transform(self) -> Optional[dict]:
        """Get current perspective transform calibration."""
        return self.perspective_transform if self.perspective_transform else None

    def update_perspective_transform(self, config: dict) -> bool:
        """Update perspective transform calibration."""
        try:
            corners = config.get('corners', [])
            edge_lengths = config.get('edge_lengths', {})

            if len(corners) != 4:
                print("Error: Perspective transform requires exactly 4 corners")
                return False

            required_edges = ['top', 'left', 'bottom']
            if not all(k in edge_lengths for k in required_edges):
                print(f"Error: edge_lengths must have {required_edges}")
                return False

            self.perspective_transform = {
                'corners': corners,
                'edge_lengths': edge_lengths
            }
            self.save_config()
            return True
        except Exception as e:
            print(f"Error updating perspective transform: {e}")
            return False

    def delete_perspective_transform(self):
        """Remove perspective transform calibration."""
        self.perspective_transform = {}
        self.save_config()

    def transform_point_to_world(
        self,
        x: float,
        y: float,
        frame_width: int,
        frame_height: int
    ) -> Optional[Tuple[float, float]]:
        """Transform image point (normalized 0-1) to world coordinates (meters)."""
        if not self.perspective_transform:
            return None

        corners = self.perspective_transform.get('corners', [])
        edge_lengths = self.perspective_transform.get('edge_lengths', {})

        if len(corners) != 4:
            return None

        # Source points in pixel coordinates
        src_points = np.float32([
            [c[0] * frame_width, c[1] * frame_height] for c in corners
        ])

        # Destination points in world coordinates (meters)
        top = edge_lengths.get('top', 10.0)
        left = edge_lengths.get('left', 15.0)
        bottom = edge_lengths.get('bottom', 10.0)

        dst_points = np.float32([
            [0, 0],           # Top-left
            [top, 0],         # Top-right
            [bottom, left],   # Bottom-right
            [0, left]         # Bottom-left
        ])

        # Compute transformation matrix
        M = cv2.getPerspectiveTransform(src_points, dst_points)

        # Transform the point
        point = np.float32([[x * frame_width, y * frame_height]])
        transformed = cv2.perspectiveTransform(point.reshape(-1, 1, 2), M)

        return (float(transformed[0][0][0]), float(transformed[0][0][1]))



