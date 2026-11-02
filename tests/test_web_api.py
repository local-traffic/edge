import pytest
import yaml

from backend.decibel_meter import DummyDecibelMeter, ThreadedDecibelMeter
from backend.events.db_handler import SQLiteHandler
from backend.events.event_manager import EventManager
from backend.processing import PCConfig
from backend.track_manager import TrackManager
from backend.web_streamer import WebStreamer
from backend.zone_manager import ZoneManager

MAIN_CROSSING_ZONE = {"name": "Main Crossing", "type": "line", "geometry": [[0.5, 0.0], [0.5, 1.0]]}
ROAD_POLYGON_ZONE = {"name": "Road polygon", "type": "polygon", "geometry": [[0, 0], [0.5, 0], [0.5, 1], [0, 1]]}


@pytest.fixture
def zone_config_path(tmp_path):
    config_path = tmp_path / "zones.yaml"
    config_path.write_text(yaml.safe_dump({"zones": [MAIN_CROSSING_ZONE]}))
    return config_path


def new_web_streamer(zone_config_path, stats_handler=None):
    event_manager = EventManager(noise_meter_thread=ThreadedDecibelMeter(DummyDecibelMeter()))
    track_manager = TrackManager()
    zone_config = yaml.safe_load(zone_config_path.read_text())
    zone_manager = ZoneManager(event_manager, track_manager, zone_config, str(zone_config_path))
    return WebStreamer(zone_manager, track_manager, PCConfig(), stats_handler=stats_handler)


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


def test_create_zone_without_geometry_is_bad_request(api_client):
    assert api_client.post("/api/zones", json={"name": "No geometry", "type": "line"}).status_code == 400


def test_update_zone_changes_geometry(api_client):
    moved_line = {**MAIN_CROSSING_ZONE, "geometry": [[0.2, 0.0], [0.2, 1.0]]}

    assert api_client.put("/api/zones/Main Crossing", json=moved_line).status_code == 200
    zones = api_client.get("/api/zones").get_json()["zones"]
    assert zones[0]["geometry"] == [[0.2, 0.0], [0.2, 1.0]]


def test_update_unknown_zone_is_not_found(api_client):
    assert api_client.put("/api/zones/Unknown", json=MAIN_CROSSING_ZONE).status_code == 404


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
