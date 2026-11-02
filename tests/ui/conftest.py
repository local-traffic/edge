import re
import subprocess
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_SCRIPT = REPO_ROOT / "scripts" / "app.sh"
APP_URL = "http://localhost:9191"
SCREENSHOT_DIR = REPO_ROOT / "test_results" / "ui"

pytestmark = pytest.mark.ui


@pytest.fixture(scope="session")
def app_url():
    if not (REPO_ROOT / "frontend" / "dist" / "index.html").exists():
        pytest.fail("frontend/dist missing, run npm --prefix frontend run build")
    subprocess.run([str(APP_SCRIPT), "start"], check=True)
    yield APP_URL
    subprocess.run([str(APP_SCRIPT), "stop"], check=True)


@pytest.fixture(scope="session")
def chromium_browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page_with_console_errors(chromium_browser, request):
    """A page plus the list of console errors it logged; a screenshot is saved for every test."""
    page = chromium_browser.new_page(viewport={"width": 1440, "height": 900})
    console_errors = []
    page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
    page.on("pageerror", lambda page_error: console_errors.append(str(page_error)))
    yield page, console_errors
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    screenshot_name = re.sub(r"[^A-Za-z0-9_-]+", "_", request.node.name).strip("_")
    page.screenshot(path=str(SCREENSHOT_DIR / f"{screenshot_name}.png"))
    page.close()
