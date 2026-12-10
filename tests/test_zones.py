import numpy as np
import pytest
import supervision as sv
import yaml

from backend.app_config import find_video_zone_config
from backend.snapshot_saver import MAX_STORED_TRAJECTORY_POINTS, trajectory_metadata
from backend.track_manager import TrackManager
from backend.zone_manager import ZoneManager
from backend.events.event_manager import SpeedMeasurement
from backend.zones import (
    FRAMES_UNTIL_A_MISSING_TRACK_IS_FORGOTTEN,
    LineZoneWrapper,
    PolygonZoneWrapper,
    compute_crossing_arrows,
)

FRAME = np.zeros((100, 100, 3), dtype=np.uint8)
CAR_CLASS_ID = 3
PERSON_CLASS_ID = 1


class QueuedEvents:
    def __init__(self):
        self.queued_events = []

    def queue_event(self, event):
        self.queued_events.append(event)


class ZoneManagerWithoutTracks:
    def get_speed_measurement(self, tracker_id, frame_width, frame_height):
        return SpeedMeasurement()

    def get_track_data(self, tracker_id):
        return None


def detection_at(center_x, center_y, tracker_id=7, class_id=CAR_CLASS_ID):
    return sv.Detections(
        xyxy=np.array([[center_x - 2, center_y - 2, center_x + 2, center_y + 2]], dtype=float),
        class_id=np.array([class_id]),
        confidence=np.array([0.9]),
        tracker_id=np.array([tracker_id]),
    )


def new_vertical_line(trigger_classes=None):
    line_zone = LineZoneWrapper("Main Crossing", (0.5, 0.0), (0.5, 1.0), trigger_classes=trigger_classes)
    line_zone.zone_manager = ZoneManagerWithoutTracks()
    return line_zone


def move_through_zone(zone, center_xs, center_y=50, moving_tracker_ids=None, **detection_fields):
    """A center_x of None is a frame in which the object is not detected."""
    queued_events = QueuedEvents()
    for center_x in center_xs:
        frame_detections = sv.Detections.empty() if center_x is None else detection_at(center_x, center_y, **detection_fields)
        zone.update(frame_detections, queued_events, original_frame=FRAME, moving_tracker_ids=moving_tracker_ids)
    return queued_events.queued_events


def test_right_to_left_crossing_is_in():
    crossing_events = move_through_zone(new_vertical_line(), [70, 30])
    assert [(event.event_type, event.direction) for event in crossing_events] == [("line_cross", "in")]


def test_parked_car_wobbling_across_the_line_does_not_cross():
    line_zone = new_vertical_line()

    parked_events = move_through_zone(line_zone, [52, 48, 52, 48, 52], moving_tracker_ids=set())
    driving_off_events = move_through_zone(line_zone, [52, 30], moving_tracker_ids={7})

    assert parked_events == []
    assert [event.direction for event in driving_off_events] == ["in"]


def test_car_missed_for_a_few_frames_crosses_once():
    crossing_events = move_through_zone(new_vertical_line(), [60, 40, None, None, 60, 40])
    assert [event.direction for event in crossing_events] == ["in"]


def test_car_missed_through_the_line_still_crosses():
    crossing_events = move_through_zone(new_vertical_line(), [60, None, None, 40])
    assert [event.direction for event in crossing_events] == ["in"]


def test_track_missing_longer_than_the_tracker_keeps_it_is_forgotten():
    line_zone = new_vertical_line()
    move_through_zone(line_zone, [60, 40] + [None] * (FRAMES_UNTIL_A_MISSING_TRACK_IS_FORGOTTEN + 1))

    assert line_zone.crossed_ids == set()
    assert line_zone.tracker_positions == {}


def test_left_to_right_crossing_is_out():
    crossing_events = move_through_zone(new_vertical_line(), [30, 70])
    assert [event.direction for event in crossing_events] == ["out"]


def test_large_jump_between_frames_is_still_counted():
    crossing_events = move_through_zone(new_vertical_line(), [99, 1])
    assert len(crossing_events) == 1


def test_track_moving_back_and_forth_is_counted_once():
    crossing_events = move_through_zone(new_vertical_line(), [30, 70, 30, 70])
    assert len(crossing_events) == 1


def test_movement_on_one_side_is_not_counted():
    assert move_through_zone(new_vertical_line(), [10, 20, 30, 40]) == []


def test_class_outside_trigger_classes_is_not_counted():
    crossing_events = move_through_zone(new_vertical_line(["car"]), [30, 70], class_id=PERSON_CLASS_ID)
    assert crossing_events == []


def test_crossing_updates_line_counters():
    line_zone = new_vertical_line()
    move_through_zone(line_zone, [30, 70])
    assert line_zone.counts == {"in": 0, "out": 1}


@pytest.mark.parametrize("line_start, line_end", [
    ((0.5, 0.0), (0.5, 1.0)),
    ((0.1, 0.3), (0.9, 0.6)),
    ((0.8, 0.9), (0.2, 0.1)),
], ids=["vertical", "slanted", "reversed"])
@pytest.mark.parametrize("direction", ["in", "out"])
def test_moving_along_drawn_arrow_counts_as_its_direction(line_start, line_end, direction):
    pixel_start = (line_start[0] * 100, line_start[1] * 100)
    pixel_end = (line_end[0] * 100, line_end[1] * 100)
    tail, head = compute_crossing_arrows(pixel_start, pixel_end)[direction]
    line_zone = LineZoneWrapper("Main Crossing", line_start, line_end)
    line_zone.zone_manager = ZoneManagerWithoutTracks()
    queued_events = QueuedEvents()
    for center_x, center_y in (tail, head):
        line_zone.update(detection_at(center_x, center_y), queued_events, original_frame=FRAME)
    assert [event.direction for event in queued_events.queued_events] == [direction]


def test_stored_detections_beyond_the_maximum_are_deleted_oldest_first(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    line_zone = LineZoneWrapper("Main Crossing", (0.5, 0.0), (0.5, 1.0), store_picture=True)
    line_zone.zone_manager = ZoneManagerWithoutTracks()
    line_zone.zone_manager.max_stored_detections = 1

    move_through_zone(line_zone, [60, 40], tracker_id=1)
    move_through_zone(line_zone, [60, 40], tracker_id=2)

    stored_metadata = [yaml.safe_load(path.read_text()) for path in (tmp_path / "snapshots").rglob("*.yaml")]
    assert [metadata["object"]["tracker_id"] for metadata in stored_metadata] == [2]


def test_event_of_a_stored_detection_names_it(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    line_zone = LineZoneWrapper("Main Crossing", (0.5, 0.0), (0.5, 1.0), store_picture=True)
    line_zone.zone_manager = ZoneManagerWithoutTracks()
    line_zone.zone_manager.max_stored_detections = 10

    [crossing_event] = move_through_zone(line_zone, [60, 40])

    [metadata_path] = (tmp_path / "snapshots").rglob("*.yaml")
    assert crossing_event.stored_detection_id == f"{metadata_path.parent.name}/{metadata_path.name.split(',')[0]}"
    assert yaml.safe_load(metadata_path.read_text())["event"]["timestamp_unix"] == crossing_event.timestamp


def test_event_of_a_zone_without_pictures_names_no_detection():
    [crossing_event] = move_through_zone(new_vertical_line(), [60, 40])
    [enter_event] = move_through_zone(new_left_half_polygon(), [80, 40])

    assert crossing_event.stored_detection_id is None
    assert enter_event.stored_detection_id is None


class ZoneManagerWithTracks(ZoneManagerWithoutTracks):
    max_stored_detections = 10

    complete_snapshot_trajectories = ZoneManager.complete_snapshot_trajectories

    def __init__(self, track_manager):
        self.track_manager = track_manager
        self.snapshot_paths_of_active_tracks = {}

    def get_track_data(self, tracker_id):
        track = self.track_manager.active_tracks[tracker_id]
        return {'points': track['points'], 'start_time': track['start_time']}


def test_stored_detection_has_box_class_and_confidence_of_every_track_point(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    track_manager = TrackManager()
    line_zone = LineZoneWrapper("Main Crossing", (0.5, 0.0), (0.5, 1.0), store_picture=True)
    line_zone.zone_manager = ZoneManagerWithTracks(track_manager)

    for center_x in (70, 60):
        track_manager.update(detection_at(center_x, 50))
    move_through_zone(line_zone, [60, 40])

    [metadata_path] = (tmp_path / "snapshots").rglob("*.yaml")
    trajectory_points = yaml.safe_load(metadata_path.read_text())["trajectory"]["points"]
    assert [(point["box"], point["class"], point["conf"]) for point in trajectory_points] == [
        ([68.0, 48.0, 72.0, 52.0], "car", 0.9),
        ([58.0, 48.0, 62.0, 52.0], "car", 0.9),
    ]


def test_stored_detection_gets_the_whole_track_when_the_track_ends(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    track_manager = TrackManager(max_missing_frames=0)
    line_zone = LineZoneWrapper("Main Crossing", (0.5, 0.0), (0.5, 1.0), store_picture=True)
    line_zone.zone_manager = ZoneManagerWithTracks(track_manager)

    track_manager.update(detection_at(60, 50))
    move_through_zone(line_zone, [60, 40])
    for center_x in (40, 30):
        track_manager.update(detection_at(center_x, 50))
    [completed_track_id] = track_manager.update(sv.Detections.empty())
    line_zone.zone_manager.complete_snapshot_trajectories(track_manager.get_completed_track(completed_track_id))

    [metadata_path] = (tmp_path / "snapshots").rglob("*.yaml")
    trajectory = yaml.safe_load(metadata_path.read_text())["trajectory"]
    assert [point["x"] for point in trajectory["points"]] == [60.0, 40.0, 30.0]
    assert trajectory["is_complete"] is True
    assert line_zone.zone_manager.snapshot_paths_of_active_tracks == {}


def test_completed_track_is_the_newest_one_of_a_tracker_id_that_came_back():
    track_manager = TrackManager(max_missing_frames=0)
    for center_x in (10, None, 80, None):
        track_manager.update(detection_at(center_x, 50) if center_x else sv.Detections.empty())

    assert track_manager.get_completed_track(7)['points'][0]['x'] == 80.0


def test_long_track_is_stored_thinned_out_from_its_first_to_its_last_point():
    trajectory_points = [{'x': index, 'y': 0, 'time': index, 'bbox': [0, 0, 1, 1], 'class_id': 3, 'confidence': 0.9}
                         for index in range(MAX_STORED_TRAJECTORY_POINTS * 3)]

    stored_points = trajectory_metadata(trajectory_points, track_start_time=0)['points']

    assert len(stored_points) == MAX_STORED_TRAJECTORY_POINTS
    assert (stored_points[0]['x'], stored_points[-1]['x']) == (0, MAX_STORED_TRAJECTORY_POINTS * 3 - 1)


def test_line_geometry_round_trips_through_to_dict():
    line_zone = new_vertical_line()
    assert line_zone.to_dict()["geometry"] == [[0.5, 0.0], [0.5, 1.0]]


def new_left_half_polygon(trigger_classes=None):
    polygon_zone = PolygonZoneWrapper(
        "Road polygon", [(0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)], trigger_classes=trigger_classes
    )
    polygon_zone.zone_manager = ZoneManagerWithoutTracks()
    return polygon_zone


def test_entering_polygon_queues_one_zone_enter():
    enter_events = move_through_zone(new_left_half_polygon(), [80, 40, 30, 20])
    assert [event.event_type for event in enter_events] == ["zone_enter"]


def test_polygon_ignores_classes_outside_trigger_classes():
    assert move_through_zone(new_left_half_polygon(["car"]), [80, 40], class_id=PERSON_CLASS_ID) == []


def test_video_zone_config_is_found_next_to_the_video(tmp_path):
    (tmp_path / "cars_2.zones.yaml").write_text("zones: []\n")
    assert find_video_zone_config(str(tmp_path / "cars_2.avi")) == str(tmp_path / "cars_2.zones.yaml")


def test_source_without_zone_config_next_to_it_has_none(tmp_path):
    assert find_video_zone_config(str(tmp_path / "biker.avi")) is None
    assert find_video_zone_config("0") is None
