from backend.decibel_meter import DummyDecibelMeter, ThreadedDecibelMeter
from backend.events.event_manager import Event, EventManager, SpeedMeasurement


class RecordedEvents:
    def __init__(self):
        self.received_events = []

    def handle_event(self, event):
        self.received_events.append(event)


def new_event(zone_name, event_type, tracker_id=7, direction=None):
    return Event(
        timestamp=0.0, zone_name=zone_name, event_type=event_type, tracker_id=tracker_id,
        class_id=3, class_name="car", confidence=0.9, direction=direction,
    )


def new_event_manager_with_recorder():
    event_manager = EventManager(noise_meter_thread=ThreadedDecibelMeter(DummyDecibelMeter()))
    recorded_events = RecordedEvents()
    event_manager.add_listener(recorded_events)
    return event_manager, recorded_events


def test_track_crossing_line_and_polygon_dispatches_both_events():
    event_manager, recorded_events = new_event_manager_with_recorder()
    event_manager.queue_event(new_event("Road polygon", "zone_enter"))
    event_manager.queue_event(new_event("Main Crossing", "line_cross", direction="in"))

    final_speed = SpeedMeasurement(is_valid=True, speed_ms=10.0)
    event_manager.finalize_event(7, final_speed)

    assert [event.zone_name for event in recorded_events.received_events] == ["Road polygon", "Main Crossing"]
    assert all(event.speed_measurement is final_speed for event in recorded_events.received_events)


def test_finalize_dispatches_only_the_completed_track():
    event_manager, recorded_events = new_event_manager_with_recorder()
    event_manager.queue_event(new_event("Main Crossing", "line_cross", tracker_id=1, direction="in"))
    event_manager.queue_event(new_event("Main Crossing", "line_cross", tracker_id=2, direction="out"))

    event_manager.finalize_event(2, SpeedMeasurement())

    assert [event.tracker_id for event in recorded_events.received_events] == [2]


def test_flush_dispatches_events_of_tracks_still_open_at_stream_end():
    event_manager, recorded_events = new_event_manager_with_recorder()
    event_manager.queue_event(new_event("Main Crossing", "line_cross", tracker_id=1, direction="in"))
    event_manager.queue_event(new_event("Main Crossing", "line_cross", tracker_id=2, direction="out"))

    event_manager.flush_pending_events()

    assert sorted(event.tracker_id for event in recorded_events.received_events) == [1, 2]
    assert event_manager.pending_events == {}
