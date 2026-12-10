import shutil
import time
from types import SimpleNamespace

import numpy as np
import pytest
import supervision as sv
import yaml

from backend.decibel_meter import DummyDecibelMeter, ThreadedDecibelMeter
from backend.events.db_handler import SQLiteHandler
from backend.events.event_broadcaster import EventBroadcaster
from backend.events.event_manager import Event, EventManager
from backend.processing import FrameTimingMetrics, PCConfig
from backend.snapshot_saver import (
    delete_oldest_detections,
    detection_size_bytes,
    save_snapshot_with_metadata,
    stored_detection_id,
)
from backend.track_manager import TrackManager
from backend.video_utils import JpegClipBuffer
from backend.web_streamer import WebStreamer
from backend.zone_manager import MAX_POINTS_PER_ZONE, MAX_ZONES_PER_DEVICE, ZoneManager

MAIN_CROSSING_ZONE = {"name": "Main Crossing", "type": "line", "geometry": [[0.5, 0.0], [0.5, 1.0]]}
ROAD_POLYGON_ZONE = {"name": "Road polygon", "type": "polygon", "geometry": [[0, 0], [0.5, 0], [0.5, 1], [0, 1]]}


@pytest.fixture
def zone_config_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # WebStreamer creates recordings/ in the working directory
    config_path = tmp_path / "zones.yaml"
    config_path.write_text(yaml.safe_dump({"zones": [MAIN_CROSSING_ZONE]}))
    return config_path


def new_web_streamer(zone_config_path, **web_streamer_options):
    event_manager = EventManager(noise_meter_thread=ThreadedDecibelMeter(DummyDecibelMeter()))
    track_manager = TrackManager()
    zone_config = yaml.safe_load(zone_config_path.read_text())
    zone_manager = ZoneManager(event_manager, track_manager, zone_config, str(zone_config_path))
    return WebStreamer(zone_manager, track_manager, PCConfig(), **web_streamer_options)


@pytest.fixture
def api_client(zone_config_path):
    return new_web_streamer(zone_config_path)._create_app().test_client()


def saved_zone_names(zone_config_path):
    return [zone["name"] for zone in yaml.safe_load(zone_config_path.read_text())["zones"]]


def test_get_zones_lists_configured_zones(api_client):
    zones_response = api_client.get("/api/zones")
    assert zones_response.status_code == 200
    assert [zone["name"] for zone in zones_response.get_json()["zones"]] == ["Main Crossing"]


def test_create_zone_saves_it_to_the_config_file(api_client, zone_config_path):
    create_response = api_client.post("/api/zones", json=ROAD_POLYGON_ZONE)

    assert create_response.status_code == 201
    assert saved_zone_names(zone_config_path) == ["Main Crossing", "Road polygon"]


def test_create_zone_with_existing_name_is_conflict(api_client):
    assert api_client.post("/api/zones", json=MAIN_CROSSING_ZONE).status_code == 409


def numbered_line_zones(zone_count: int) -> list[dict]:
    return [MAIN_CROSSING_ZONE | {"name": f"Line {zone_number:02}"} for zone_number in range(zone_count)]


def test_zone_beyond_the_zone_limit_is_conflict(api_client, zone_config_path):
    for line_zone in numbered_line_zones(MAX_ZONES_PER_DEVICE - 1):
        assert api_client.post("/api/zones", json=line_zone).status_code == 201

    over_limit_response = api_client.post("/api/zones", json=ROAD_POLYGON_ZONE)

    assert over_limit_response.status_code == 409
    assert over_limit_response.get_json()["error"] == f"At most {MAX_ZONES_PER_DEVICE} zones per device"
    assert len(saved_zone_names(zone_config_path)) == MAX_ZONES_PER_DEVICE


def test_zones_beyond_the_zone_limit_in_the_config_file_are_skipped(zone_config_path):
    zone_config_path.write_text(yaml.safe_dump({"zones": numbered_line_zones(MAX_ZONES_PER_DEVICE + 5)}))

    zones = new_web_streamer(zone_config_path)._create_app().test_client().get("/api/zones").get_json()["zones"]

    assert [zone["name"] for zone in zones] == [zone["name"] for zone in numbered_line_zones(MAX_ZONES_PER_DEVICE)]


def test_the_config_file_is_saved_with_the_loaded_zones_only(zone_config_path):
    zone_config_path.write_text(yaml.safe_dump({"zones": numbered_line_zones(MAX_ZONES_PER_DEVICE + 2)}))
    api_client = new_web_streamer(zone_config_path)._create_app().test_client()

    assert api_client.delete("/api/zones/Line 00").status_code == 200

    line_zone_names = [zone["name"] for zone in numbered_line_zones(MAX_ZONES_PER_DEVICE)]
    assert saved_zone_names(zone_config_path) == line_zone_names[1:]


@pytest.mark.parametrize("invalid_zone", [
    MAIN_CROSSING_ZONE | {"name": "Three point line", "geometry": [[0, 0], [0.5, 0.5], [1, 1]]},
    ROAD_POLYGON_ZONE | {"geometry": [[0, 0], [1, 0]]},
    ROAD_POLYGON_ZONE | {"geometry": [[index / MAX_POINTS_PER_ZONE, 0.5] for index in range(MAX_POINTS_PER_ZONE + 1)]},
    ROAD_POLYGON_ZONE | {"geometry": [[0, 0], [1.2, 0], [1, 1]]},
    ROAD_POLYGON_ZONE | {"type": "circle"},
    ROAD_POLYGON_ZONE | {"name": ""},
    ROAD_POLYGON_ZONE | {"name": "x" * 101},
])
def test_create_zone_the_server_would_reject_is_bad_request(api_client, zone_config_path, invalid_zone):
    create_response = api_client.post("/api/zones", json=invalid_zone)

    assert create_response.status_code == 400
    assert create_response.get_json()["error"]
    assert saved_zone_names(zone_config_path) == ["Main Crossing"]


def test_create_zone_without_geometry_is_bad_request(api_client):
    assert api_client.post("/api/zones", json={"name": "No geometry", "type": "line"}).status_code == 400


def test_update_zone_changes_geometry(api_client):
    moved_line = {**MAIN_CROSSING_ZONE, "geometry": [[0.2, 0.0], [0.2, 1.0]]}

    assert api_client.put("/api/zones/Main Crossing", json=moved_line).status_code == 200
    zones = api_client.get("/api/zones").get_json()["zones"]
    assert zones[0]["geometry"] == [[0.2, 0.0], [0.2, 1.0]]


def test_update_zone_by_id_changes_it(api_client):
    zone_id = api_client.get("/api/zones").get_json()["zones"][0]["id"]

    assert api_client.put(f"/api/zones/{zone_id}", json={"name": "Renamed crossing"}).status_code == 200
    assert [zone["name"] for zone in api_client.get("/api/zones").get_json()["zones"]] == ["Renamed crossing"]


def test_update_zone_with_invalid_geometry_changes_nothing(api_client, zone_config_path):
    update_response = api_client.put("/api/zones/Main Crossing", json={"type": "polygon", "geometry": [[0, 0], [1, 1]]})

    assert update_response.status_code == 400
    assert yaml.safe_load(zone_config_path.read_text())["zones"][0]["geometry"] == MAIN_CROSSING_ZONE["geometry"]
    assert api_client.get("/api/zones").get_json()["zones"][0]["type"] == "line"


def test_update_unknown_zone_is_not_found(api_client):
    assert api_client.put("/api/zones/Unknown", json=MAIN_CROSSING_ZONE).status_code == 404


def test_rename_to_an_existing_zone_name_is_conflict(api_client, zone_config_path):
    api_client.post("/api/zones", json=ROAD_POLYGON_ZONE)

    rename_response = api_client.put("/api/zones/Road polygon", json=ROAD_POLYGON_ZONE | {"name": "Main Crossing"})

    assert rename_response.status_code == 409
    assert saved_zone_names(zone_config_path) == ["Main Crossing", "Road polygon"]


def test_duplicate_zone_name_in_the_config_file_is_skipped(zone_config_path):
    zone_config_path.write_text(yaml.safe_dump({"zones": [MAIN_CROSSING_ZONE, MAIN_CROSSING_ZONE | {"type": "line"}]}))

    zones = new_web_streamer(zone_config_path)._create_app().test_client().get("/api/zones").get_json()["zones"]

    assert [zone["name"] for zone in zones] == ["Main Crossing"]


def test_delete_unknown_zone_is_not_found(api_client):
    assert api_client.delete("/api/zones/Unknown").status_code == 404


def test_delete_zone_removes_it_from_the_config_file(api_client, zone_config_path):
    assert api_client.delete("/api/zones/Main Crossing").status_code == 200
    assert saved_zone_names(zone_config_path) == []


def test_threshold_is_set_and_persisted(api_client, zone_config_path):
    assert api_client.post("/api/threshold", json={"threshold": 0.45}).status_code == 200

    assert api_client.get("/api/threshold").get_json() == {"threshold": 0.45}
    assert yaml.safe_load(zone_config_path.read_text())["detection_settings"] == {"conf_threshold": 0.45}


def test_threshold_outside_zero_to_one_is_rejected(api_client):
    assert api_client.post("/api/threshold", json={"threshold": 1.5}).status_code == 400


def test_config_exposes_model_settings(api_client):
    assert api_client.get("/api/config").get_json()["model_type"] == "yolo"


def test_stats_without_stats_handler_is_unavailable(api_client):
    assert api_client.get("/api/stats").status_code == 503


def test_stats_with_empty_sqlite_returns_empty_list(zone_config_path, tmp_path):
    sqlite_handler = SQLiteHandler(db_path=str(tmp_path / "traffic_stats.db"))
    try:
        api_client = new_web_streamer(zone_config_path, stats_handler=sqlite_handler)._create_app().test_client()
        stats_response = api_client.get("/api/stats?duration=1")
    finally:
        sqlite_handler.stop()

    assert stats_response.status_code == 200
    assert stats_response.get_json() == {"stats": []}


def test_metrics_before_first_frame_are_unavailable(api_client):
    assert api_client.get("/metrics").status_code == 503


class OneCarDetector:
    def predict(self, image, conf_threshold=0.3):
        return sv.Detections(
            xyxy=np.array([[10.0, 10.0, 50.0, 40.0]]), confidence=np.array([0.8]), class_id=np.array([3])
        )


def save_car_snapshot(snapshot_dir, zone_name="Main Crossing", event_type="line_cross", class_name="car"):
    return save_snapshot_with_metadata(
        frame=np.full((120, 160, 3), 128, dtype=np.uint8), timestamp=1767225600.0 + len(list(snapshot_dir.rglob("*.yaml"))),
        zone_name=zone_name, event_type=event_type, tracker_id=7, class_id=3, class_name=class_name,
        confidence=0.9, bounding_box=[10, 10, 50, 40], direction="in", base_dir=str(snapshot_dir),
    )


@pytest.fixture
def snapshot_api_client(zone_config_path, tmp_path):
    snapshot_dir = tmp_path / "snapshots"
    save_car_snapshot(snapshot_dir)
    save_car_snapshot(snapshot_dir, zone_name="Road polygon", event_type="zone_enter", class_name="truck")
    web_streamer = new_web_streamer(zone_config_path, snapshot_dir=str(snapshot_dir), detector=OneCarDetector())
    return web_streamer._create_app().test_client()


def test_detections_without_snapshot_dir_are_empty(api_client):
    detections_response = api_client.get("/api/detections")

    assert detections_response.status_code == 200
    assert detections_response.get_json()["detections"] == []


def test_detections_list_snapshots_with_filters(snapshot_api_client):
    all_detections = snapshot_api_client.get("/api/detections").get_json()
    truck_detections = snapshot_api_client.get("/api/detections?class_name=truck").get_json()

    assert all_detections["total"] == 2
    assert all_detections["zones"] == ["Main Crossing", "Road polygon"]
    assert all_detections["event_types"] == ["line_cross", "zone_enter"]
    assert [detection["zone_name"] for detection in truck_detections["detections"]] == ["Road polygon"]


def test_detections_are_listed_oldest_or_newest_first_across_zones(zone_config_path, tmp_path):
    snapshot_dir = tmp_path / "snapshots"
    for zone_name in ["Main Crossing", "Road polygon", "Main Crossing"]:
        save_car_snapshot(snapshot_dir, zone_name=zone_name)
    api_client = new_web_streamer(zone_config_path, snapshot_dir=str(snapshot_dir))._create_app().test_client()

    oldest_first = api_client.get("/api/detections").get_json()["detections"]
    newest_first = api_client.get("/api/detections?newest_first=true&limit=2").get_json()

    assert [detection["zone_name"] for detection in oldest_first] == ["Main Crossing", "Road polygon", "Main Crossing"]
    assert [detection["zone_name"] for detection in newest_first["detections"]] == ["Main Crossing", "Road polygon"]
    assert newest_first["detections"][0]["id"] > oldest_first[0]["id"]
    assert newest_first["total"] == 3


def test_detections_tell_the_position_of_a_stored_detection(zone_config_path, tmp_path):
    snapshot_dir = tmp_path / "snapshots"
    metadata_paths = [save_car_snapshot(snapshot_dir, zone_name=zone_name) for zone_name in ["Main", "Road", "Main"]]
    api_client = new_web_streamer(zone_config_path, snapshot_dir=str(snapshot_dir))._create_app().test_client()
    middle_detection_id = stored_detection_id(metadata_paths[1])
    newest_detection_id = stored_detection_id(metadata_paths[2])

    def position_of(query):
        return api_client.get(f"/api/detections?limit=1&{query}").get_json()["position"]

    assert position_of(f"detection={middle_detection_id}") == 1
    assert position_of(f"detection={newest_detection_id}") == 2
    assert position_of(f"detection={newest_detection_id}&newest_first=true") == 0
    assert position_of("detection=20250101-Main/000000.000000") is None
    assert position_of("") is None


def test_detection_metadata_image_and_thumbnail(snapshot_api_client):
    metadata = snapshot_api_client.get("/api/detections/metadata/0").get_json()
    annotated_image_response = snapshot_api_client.get("/api/image/0?threshold=0.5")
    thumbnail_response = snapshot_api_client.get("/api/thumbnail/0")

    assert metadata["object"]["class_name"] == "car"
    assert annotated_image_response.mimetype == "image/jpeg" and annotated_image_response.data
    assert thumbnail_response.mimetype == "image/jpeg" and thumbnail_response.data


def test_detection_metadata_belongs_to_the_listed_detection_while_new_ones_arrive(snapshot_api_client, tmp_path):
    snapshot_api_client.get("/api/detections")
    save_car_snapshot(tmp_path / "snapshots", zone_name="A new first zone", class_name="bus")

    metadata = snapshot_api_client.get("/api/detections/metadata/0").get_json()

    assert metadata["object"]["class_name"] == "car"


def test_detection_with_invalid_index_is_bad_request(snapshot_api_client):
    assert snapshot_api_client.get("/api/image/9").status_code == 400
    assert snapshot_api_client.get("/api/thumbnail/9").status_code == 400
    assert snapshot_api_client.get("/api/detections/metadata/9").status_code == 400


def test_max_stored_detections_is_saved_and_the_oldest_are_deleted(zone_config_path, tmp_path):
    snapshot_dir = tmp_path / "snapshots"
    save_car_snapshot(snapshot_dir, zone_name="Road polygon")
    for _ in range(3):
        save_car_snapshot(snapshot_dir)
    api_client = new_web_streamer(zone_config_path)._create_app().test_client()
    assert api_client.get("/api/detections/storage").get_json()["max_stored_detections"] == 3000

    storage_response = api_client.post("/api/detections/storage", json={"max_stored_detections": 2})

    assert storage_response.get_json()["stored_detections"] == 2
    assert api_client.get("/api/detections/storage").get_json()["max_stored_detections"] == 2
    assert yaml.safe_load(zone_config_path.read_text())["detection_settings"]["max_stored_detections"] == 2
    assert [path.name.split("-", 1)[1] for path in snapshot_dir.iterdir()] == ["Main%20Crossing"]
    assert len(list(snapshot_dir.rglob("*.jpg"))) == 4
    for invalid_maximum in [0, "5", True, 2.5, None]:
        assert api_client.post("/api/detections/storage", json={"max_stored_detections": invalid_maximum}).status_code == 400


def test_detections_are_capped_at_half_of_the_space_free_for_them(zone_config_path, tmp_path, monkeypatch):
    snapshot_dir = tmp_path / "snapshots"
    for _ in range(4):
        save_car_snapshot(snapshot_dir)
    detection_bytes = detection_size_bytes(str(next(snapshot_dir.rglob("*.yaml"))))
    monkeypatch.setattr(shutil, "disk_usage", lambda path: SimpleNamespace(free=detection_bytes * 2))
    api_client = new_web_streamer(zone_config_path)._create_app().test_client()

    storage = api_client.get("/api/detections/storage").get_json()
    deleted_count = delete_oldest_detections(3000, str(snapshot_dir))

    assert storage["detections_fitting_in_free_space_share"] == 3
    assert storage["effective_max_stored_detections"] == 3
    assert deleted_count == 1
    assert len(list(snapshot_dir.rglob("*.yaml"))) == 3


CALIBRATION = {
    "corners": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]],
    "edge_lengths": {"top": 10.0, "left": 15.0, "bottom": 10.0},
}


def test_perspective_is_saved_and_deleted(api_client, zone_config_path):
    assert api_client.get("/api/perspective").get_json()["enabled"] is False

    assert api_client.post("/api/perspective", json=CALIBRATION).status_code == 200
    assert api_client.get("/api/perspective").get_json()["enabled"] is True
    assert yaml.safe_load(zone_config_path.read_text())["perspective_transform"] == CALIBRATION

    assert api_client.delete("/api/perspective").status_code == 200
    assert api_client.get("/api/perspective").get_json()["enabled"] is False


def test_speed_is_measured_after_perspective_is_saved_and_not_after_delete(zone_config_path):
    web_streamer = new_web_streamer(zone_config_path)
    api_client = web_streamer._create_app().test_client()
    track_points = [{"x": 100 + 20 * index, "y": 360, "time": 0.1 * index} for index in range(6)]
    speed_calculator = web_streamer.track_manager.speed_calculator
    assert not speed_calculator.calculate(track_points, 1280, 720).is_valid

    api_client.post("/api/perspective", json=CALIBRATION)
    assert speed_calculator.calculate(track_points, 1280, 720).is_valid

    api_client.delete("/api/perspective")
    assert not speed_calculator.calculate(track_points, 1280, 720).is_valid


def test_perspective_with_three_corners_or_missing_edge_is_rejected(api_client):
    three_corners = {**CALIBRATION, "corners": CALIBRATION["corners"][:3]}
    missing_bottom_edge = {**CALIBRATION, "edge_lengths": {"top": 10.0, "left": 15.0}}

    assert api_client.post("/api/perspective", json=three_corners).status_code == 400
    assert api_client.post("/api/perspective", json=missing_bottom_edge).status_code == 400


def test_camera_controls_are_unavailable_for_video_files(api_client):
    assert api_client.get("/api/camera/settings").get_json()["is_picamera"] is False
    assert api_client.post("/api/camera/settings", json={"af_window": [0, 0, 1, 1]}).status_code == 400
    assert api_client.post("/api/camera/reset").status_code == 400


def test_track_history_length_is_set(api_client):
    assert api_client.post("/api/tracks/settings", json={"history_length": 5}).status_code == 200

    assert api_client.get("/api/tracks").get_json() == {"tracks": [], "history_length": 5}
    assert api_client.post("/api/tracks/settings", json={"history_length": 0}).status_code == 400


def test_noise_devices_include_the_dummy_device(api_client, zone_config_path):
    device_names = [device["name"] for device in api_client.get("/api/noise/devices").get_json()]

    assert "Dummy - 0 dB(A)" in device_names
    assert api_client.post("/api/noise/device", json={"device_index": -1}).status_code == 200
    assert yaml.safe_load(zone_config_path.read_text())["noise_measurement"] == {"device_index": -1}
    assert api_client.get("/api/noise/level?n=5").get_json()["device_index"] == -1


def test_save_clip_writes_the_last_seconds_of_the_clip_buffer(zone_config_path, tmp_path):
    clip_buffer = JpegClipBuffer(buffer_duration=3.0, fps=10)
    api_client = new_web_streamer(zone_config_path, clip_buffer=clip_buffer)._create_app().test_client()
    assert api_client.post("/api/clip/save").status_code == 400

    for _ in range(40):
        clip_buffer.add_frame(np.zeros((48, 64, 3), dtype=np.uint8))
    whole_buffer_response = api_client.post("/api/clip/save")
    half_buffer_response = api_client.post("/api/clip/save", json={"seconds": 1.5})

    assert whole_buffer_response.get_json()["frames"] == 30
    assert half_buffer_response.get_json()["frames"] == 15
    assert (tmp_path / "recordings" / half_buffer_response.get_json()["filename"]).exists()
    assert api_client.post("/api/clip/save", json={"seconds": 3.5}).status_code == 400
    assert api_client.post("/api/clip/save", json={"seconds": 0}).status_code == 400
    assert api_client.post("/api/clip/save", json={"seconds": "10"}).status_code == 400
    assert api_client.post("/api/clip/save", json={"seconds": True}).status_code == 400


def test_only_the_newest_five_clips_are_kept_and_downloadable(zone_config_path, tmp_path):
    clip_buffer = JpegClipBuffer(buffer_duration=1.0, fps=10)
    api_client = new_web_streamer(zone_config_path, clip_buffer=clip_buffer)._create_app().test_client()
    clip_buffer.add_frame(np.zeros((48, 64, 3), dtype=np.uint8))
    (tmp_path / "recordings" / "event_20260101_000000.avi").write_bytes(b"event clip")

    saved_filenames = [api_client.post("/api/clip/save").get_json()["filename"] for _ in range(6)]
    clips_response = api_client.get("/api/clips").get_json()

    assert clips_response["buffer_seconds"] == 1.0
    assert clips_response["saved_clip_limit"] == 5
    assert [clip["filename"] for clip in clips_response["clips"]] == saved_filenames[:0:-1]
    assert not (tmp_path / "recordings" / saved_filenames[0]).exists()
    assert (tmp_path / "recordings" / "event_20260101_000000.avi").exists()
    download_response = api_client.get(f"/api/clips/{saved_filenames[-1]}")
    assert download_response.status_code == 200
    assert "attachment" in download_response.headers["Content-Disposition"]
    assert api_client.get("/api/clips/event_20260101_000000.avi").status_code == 404
    assert api_client.get(f"/api/clips/{saved_filenames[0]}").status_code == 404


def test_metrics_are_averaged_after_frames(zone_config_path):
    web_streamer = new_web_streamer(zone_config_path)
    api_client = web_streamer._create_app().test_client()

    web_streamer.update_metrics(FrameTimingMetrics(inference_ms=10.0))
    web_streamer.update_metrics(FrameTimingMetrics(inference_ms=20.0))

    assert api_client.get("/metrics").get_json()["inference_ms"] == 15.0


def test_broadcast_event_names_its_stored_detection():
    event_broadcaster = EventBroadcaster()
    event_broadcaster.handle_event(Event(
        timestamp=1767225600.0, zone_name="Main", event_type="line_cross", tracker_id=7, class_id=3,
        class_name="car", confidence=0.9, stored_detection_id="20260101-Main/010000.000000"))

    [broadcast_event] = event_broadcaster.get_recent_events()

    assert broadcast_event["stored_detection_id"] == "20260101-Main/010000.000000"


def test_event_stream_sends_first_chunk_before_any_event(zone_config_path):
    web_streamer = new_web_streamer(zone_config_path)
    web_streamer.event_broadcaster = EventBroadcaster()
    api_client = web_streamer._create_app().test_client()

    request_start_time = time.monotonic()
    stream_response = api_client.get("/api/events/stream", buffered=False)
    first_chunk = next(stream_response.response)
    seconds_to_first_chunk = time.monotonic() - request_start_time
    stream_response.close()

    assert stream_response.mimetype == "text/event-stream"
    assert first_chunk.startswith(b":")
    assert seconds_to_first_chunk < 2


@pytest.fixture
def fake_report_server():
    from fake_report_server import FakeReportServer

    return FakeReportServer()


@pytest.fixture
def server_api_client(zone_config_path, tmp_path, fake_report_server):
    from backend.server_report.bucket_accumulator import TrafficBucketAccumulator
    from backend.server_report.report_sender import ServerReportSender
    from backend.server_report.server_link import ServerLink

    server_link = ServerLink(tmp_path, http_session=fake_report_server.session())
    sender = ServerReportSender(server_link, TrafficBucketAccumulator(None))
    return new_web_streamer(zone_config_path, server_report_sender=sender)._create_app().test_client()


def test_server_link_status_before_pairing(server_api_client):
    link_status = server_api_client.get("/api/server_link").get_json()

    assert link_status["is_reporting_enabled"] is True
    assert link_status["status"] == "not_paired"


def test_server_link_status_when_reporting_is_off(api_client):
    assert api_client.get("/api/server_link").get_json() == {"is_reporting_enabled": False}


def test_pairing_through_the_api_shows_owner_and_device(server_api_client, fake_report_server):
    pair_response = server_api_client.post(
        "/api/server_link", json={"pairing_link": "https://localtraffic.test/pair/K7M4-Q2XP"}
    )

    assert pair_response.status_code == 200
    link_status = server_api_client.get("/api/server_link").get_json()
    assert (link_status["status"], link_status["owner_name"], link_status["device_name"]) == ("active", "Jana N.", "Window")
    assert (link_status["queued_buckets"], link_status["late_event_count"]) == (0, 0)


def test_failed_pairing_answers_the_server_message(server_api_client, fake_report_server):
    fake_report_server.answer_next("pair", 404, {"error": "unknown_code", "message": "pairing code not found"})

    pair_response = server_api_client.post(
        "/api/server_link", json={"pairing_link": "https://localtraffic.test/pair/K7M4-Q2XP"}
    )

    assert pair_response.status_code == 400
    assert pair_response.get_json()["error"] == "pairing code not found"


def test_pairing_without_a_link_is_bad_request(server_api_client):
    assert server_api_client.post("/api/server_link", json={}).status_code == 400


def test_pairing_twice_is_conflict(server_api_client):
    server_api_client.post("/api/server_link", json={"pairing_link": "https://localtraffic.test/pair/K7M4-Q2XP"})

    second_pair = server_api_client.post("/api/server_link", json={"pairing_link": "https://localtraffic.test/pair/X"})

    assert second_pair.status_code == 409


def test_unpairing_through_the_api(server_api_client, fake_report_server):
    server_api_client.post("/api/server_link", json={"pairing_link": "https://localtraffic.test/pair/K7M4-Q2XP"})

    assert server_api_client.delete("/api/server_link").status_code == 200

    assert server_api_client.get("/api/server_link").get_json()["status"] == "not_paired"
    assert fake_report_server.reports_to("unpair")
