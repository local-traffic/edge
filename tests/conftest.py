import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

collect_ignore_glob = ["tests_technology/*"]
if importlib.util.find_spec("playwright") is None:  # the Pi venv has no Playwright
    collect_ignore_glob.append("ui/*")


def pytest_addoption(parser):
    parser.addoption("--model_type", default="yolo", help="detector used by the video pipeline tests")
    parser.addoption("--model_path", default="yolov8n.pt", help="model file, relative to the repo root")
    parser.addoption("--ui", action="store_true", help="run the Playwright UI tests (start the app on a test video)")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--ui"):
        return
    skip_ui = pytest.mark.skip(reason="UI test, run with --ui")
    for item in items:
        if "ui" in item.keywords:
            item.add_marker(skip_ui)
