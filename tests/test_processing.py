import time

import cv2
import numpy as np
import pytest
import yaml

from backend.processing import PCConfig, setup_pipeline
from backend.video_source import BaseVideoSource
from backend.video_utils import EventVideoWriter

PI_CAMERA_FPS = 15


class FifteenFpsCamera(BaseVideoSource):
    def read(self):
        return False, None

    def release(self):
        pass

    def get_fps(self):
        return PI_CAMERA_FPS

    def is_opened(self):
        return True


@pytest.fixture
def fifteen_fps_pipeline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("POSTGRES_CONNECTION_STRING", raising=False)
    monkeypatch.setattr("backend.processing.load_dotenv", lambda: None)
    (tmp_path / "zones.yaml").write_text(yaml.safe_dump({"zones": []}))
    pipeline_config = PCConfig(
        model_type="motion", zone_config=str(tmp_path / "zones.yaml"), audio_device_index=-1, buffer_size=3.0
    )
    pipeline = setup_pipeline(pipeline_config, FifteenFpsCamera())
    yield pipeline
    pipeline["sqlite_handler"].stop()
    pipeline["video_writer"].stop()


def test_pre_event_buffer_holds_buffer_size_seconds_at_source_fps(fifteen_fps_pipeline):
    ring_buffer = fifteen_fps_pipeline["ring_buffer"]

    assert ring_buffer.fps == PI_CAMERA_FPS
    assert ring_buffer.maxlen == 3 * PI_CAMERA_FPS


def test_clip_buffer_holds_thirty_seconds_at_source_fps(fifteen_fps_pipeline):
    clip_buffer = fifteen_fps_pipeline["clip_buffer"]

    assert clip_buffer.fps == PI_CAMERA_FPS
    assert clip_buffer.jpeg_frames.maxlen == 30 * PI_CAMERA_FPS


def test_event_clips_are_written_at_source_fps(fifteen_fps_pipeline):
    assert fifteen_fps_pipeline["video_writer"].fps == PI_CAMERA_FPS


def test_event_video_writer_writes_pre_event_frames_at_its_fps(tmp_path):
    event_video_writer = EventVideoWriter(output_dir=str(tmp_path), fps=PI_CAMERA_FPS)
    pre_event_frames = [np.full((48, 64, 3), frame_number, dtype=np.uint8) for frame_number in range(30)]

    event_video_writer.save_video(pre_event_frames, "event")
    event_video_writer.is_recording = False
    time.sleep(0.5)
    event_video_writer.stop()

    clip_path = next(tmp_path.glob("event_*.avi"))
    clip_capture = cv2.VideoCapture(str(clip_path))
    assert clip_capture.get(cv2.CAP_PROP_FPS) == PI_CAMERA_FPS
    assert int(clip_capture.get(cv2.CAP_PROP_FRAME_COUNT)) == 30


def build_pipeline(tmp_path, monkeypatch, **config_fields):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("POSTGRES_CONNECTION_STRING", raising=False)
    monkeypatch.setattr("backend.processing.load_dotenv", lambda: None)
    (tmp_path / "zones.yaml").write_text(yaml.safe_dump({"zones": []}))
    pipeline_config = PCConfig(
        model_type="motion", zone_config=str(tmp_path / "zones.yaml"), audio_device_index=-1, **config_fields
    )
    return setup_pipeline(pipeline_config, FifteenFpsCamera())


def stop_pipeline_threads(pipeline):
    pipeline["sqlite_handler"].stop()
    pipeline["video_writer"].stop()
    if pipeline.get("server_report_sender"):
        pipeline["server_report_sender"].stop()


def test_server_reporting_keeps_its_link_next_to_the_zone_config(tmp_path, monkeypatch):
    pipeline = build_pipeline(tmp_path, monkeypatch)

    assert pipeline["server_link"].state_path == tmp_path / "server_link.yaml"
    assert pipeline["server_report_sender"].bucket_accumulator in pipeline["event_manager"].listeners
    stop_pipeline_threads(pipeline)


def test_server_reporting_can_be_switched_off(tmp_path, monkeypatch):
    pipeline = build_pipeline(tmp_path, monkeypatch, server_reporting=False)

    assert pipeline["server_report_sender"] is None
    stop_pipeline_threads(pipeline)
