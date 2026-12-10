import json
import shutil
from pathlib import Path

import pytest
import yaml

from backend.events.zone_count_report import find_count_mismatches
from backend.processing import PCConfig, run_processing_loop
from backend.video_source import OpenCVVideoSource

REPO_ROOT = Path(__file__).resolve().parent.parent
TEST_VIDEOS_DIR = REPO_ROOT / "test_videos"

pytestmark = pytest.mark.slow


def find_zone_config_path(video_path):
    return video_path.with_suffix(".zones.yaml")


def find_expected_counts_path(video_path):
    return video_path.with_suffix(".expected.yaml")


def find_videos_with_zone_configs():
    if not TEST_VIDEOS_DIR.is_dir():
        return []
    return sorted(
        video_path.name
        for video_path in TEST_VIDEOS_DIR.iterdir()
        if video_path.suffix != ".yaml" and find_zone_config_path(video_path).exists()
    )


def find_videos_without_perspective_calibration():
    return [
        video_name for video_name in find_videos_with_zone_configs()
        if "perspective_transform" not in yaml.safe_load(find_zone_config_path(TEST_VIDEOS_DIR / video_name).read_text())
    ]


def find_videos_with_expected_counts():
    return [
        video_name for video_name in find_videos_with_zone_configs()
        if find_expected_counts_path(TEST_VIDEOS_DIR / video_name).exists()
    ]


def run_video_through_pipeline(video_name, model_type, model_path, work_dir):
    video_path = TEST_VIDEOS_DIR / video_name
    shutil.copy(find_zone_config_path(video_path), work_dir / "zones.yaml")
    pipeline_config = PCConfig(
        model_type=model_type,
        model_path=str(REPO_ROOT / model_path),
        web_stream=False,
        audio_device_index=-1,
        zone_config=str(work_dir / "zones.yaml"),
        report_json=str(work_dir / "report.json"),
        server_reporting=False,
    )
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.chdir(work_dir)
        monkeypatch.delenv("POSTGRES_CONNECTION_STRING", raising=False)
        monkeypatch.setattr("backend.processing.load_dotenv", lambda: None)
        run_processing_loop(OpenCVVideoSource(str(video_path)), pipeline_config)
    return json.loads((work_dir / "report.json").read_text())


@pytest.fixture(scope="module")
def pipeline_reports_by_video():
    return {}


@pytest.fixture
def pipeline_report(request, video_name, pipeline_reports_by_video, tmp_path_factory):
    if video_name not in pipeline_reports_by_video:
        pipeline_reports_by_video[video_name] = run_video_through_pipeline(
            video_name,
            request.config.getoption("--model_type"),
            request.config.getoption("--model_path"),
            tmp_path_factory.mktemp(Path(video_name).stem),
        )
    return pipeline_reports_by_video[video_name]


@pytest.mark.parametrize("video_name", find_videos_with_zone_configs())
def test_pipeline_runs_video_without_frame_errors(pipeline_report):
    assert pipeline_report["frames"] > 0
    assert pipeline_report["frame_errors"] == 0


@pytest.mark.parametrize("video_name", find_videos_without_perspective_calibration())
def test_line_crossings_are_dispatched_without_perspective_calibration(pipeline_report):
    line_cross_events = [event for event in pipeline_report["events"] if event["event_type"] == "line_cross"]
    assert line_cross_events
    assert all(not event["speed"]["is_valid"] for event in line_cross_events)


@pytest.mark.parametrize("video_name", find_videos_with_expected_counts())
def test_counts_match_hand_counted_expectations(video_name, pipeline_report):
    expected = yaml.safe_load(find_expected_counts_path(TEST_VIDEOS_DIR / video_name).read_text())
    if expected.get("known_failure"):
        pytest.xfail(expected["known_failure"])

    mismatches = find_count_mismatches(pipeline_report["zones"], expected["zones"], expected.get("tolerance", 0))

    assert not mismatches, "\n".join(mismatches)
