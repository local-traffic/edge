import numpy as np
import supervision as sv

from backend.processing import PCConfig, new_tracker

CAR_CLASS_ID = 3


def car_detections(boxes, confidence=0.9):
    return sv.Detections(
        xyxy=np.array(boxes, dtype=float),
        class_id=np.full(len(boxes), CAR_CLASS_ID),
        confidence=np.full(len(boxes), confidence),
    )


def test_new_track_gets_its_id_from_the_second_frame():
    bytetrack_tracker = new_tracker(PCConfig(), fps=30)

    first_frame_detections = bytetrack_tracker.update_with_detections(car_detections([[100, 100, 160, 140]]))
    second_frame_detections = bytetrack_tracker.update_with_detections(car_detections([[102, 100, 162, 140]]))

    assert len(first_frame_detections) == 0
    assert len(second_frame_detections) == 1


def test_car_moving_slowly_keeps_one_tracker_id():
    bytetrack_tracker = new_tracker(PCConfig(), fps=30)

    tracker_ids_per_frame = [
        list(bytetrack_tracker.update_with_detections(car_detections([[100 + step, 100, 160 + step, 140]])).tracker_id)
        for step in range(0, 50, 5)
    ][1:]

    assert all(len(tracker_ids) == 1 for tracker_ids in tracker_ids_per_frame)
    assert len({tracker_ids[0] for tracker_ids in tracker_ids_per_frame}) == 1


def test_no_unconfirmed_tracker_ids_reach_the_pipeline():
    bytetrack_tracker = new_tracker(PCConfig(), fps=30)

    for frame_number in range(5):
        low_confidence_detections = car_detections([[300, 300, 340, 330]], confidence=0.2)
        tracked_detections = bytetrack_tracker.update_with_detections(low_confidence_detections)
        assert all(tracker_id >= 0 for tracker_id in tracked_detections.tracker_id)


def test_frame_without_detections_returns_empty_tracked_detections():
    bytetrack_tracker = new_tracker(PCConfig(), fps=30)
    bytetrack_tracker.update_with_detections(car_detections([[100, 100, 160, 140]]))

    tracked_detections = bytetrack_tracker.update_with_detections(sv.Detections.empty())

    assert len(tracked_detections) == 0
    assert len(list(tracked_detections.tracker_id)) == 0


def test_two_cars_get_different_tracker_ids():
    bytetrack_tracker = new_tracker(PCConfig(), fps=30)
    two_cars = car_detections([[100, 100, 160, 140], [400, 100, 460, 140]])

    bytetrack_tracker.update_with_detections(two_cars)
    tracked_detections = bytetrack_tracker.update_with_detections(two_cars)

    assert len(set(tracked_detections.tracker_id)) == 2
