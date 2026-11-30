"""Playwright UI tests against the app running a test video.

Environment, for watching or debugging the tests:
  UI_HEADED=1          show the browser window instead of running headless
  UI_SLOW_MO=300       pause in ms after every browser action, so a headed run can be followed
  UI_BROWSER_PATH=...  use an installed Chromium, e.g. /usr/bin/chromium, instead of `playwright install`
  PWDEBUG=1            (Playwright itself) headed run with the Inspector, stepping action by action
A failed test leaves a trace in test_results/ui/<test>.trace.zip: `uv run playwright show-trace <file>`.
"""

import os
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


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Keeps the outcome of the test call on the item, so a fixture can tell whether its test failed."""
    outcome = yield
    test_report = outcome.get_result()
    if test_report.when == "call":
        item.call_failed = test_report.failed


@pytest.fixture(scope="session")
def app_url():
    if not (REPO_ROOT / "frontend" / "dist" / "index.html").exists():
        pytest.fail("frontend/dist missing, run npm --prefix frontend run build")
    subprocess.run([str(APP_SCRIPT), "start"], check=True)
    yield APP_URL
    subprocess.run([str(APP_SCRIPT), "stop"], check=True)


def browser_launch_options():
    """Launch options from UI_HEADED, UI_SLOW_MO and UI_BROWSER_PATH; none set = headless downloaded Chromium."""
    launch_options = {
        "headless": os.environ.get("UI_HEADED") != "1",
        "slow_mo": float(os.environ.get("UI_SLOW_MO", "0")),
    }
    if os.environ.get("UI_BROWSER_PATH"):
        launch_options["executable_path"] = os.environ["UI_BROWSER_PATH"]
    return launch_options


@pytest.fixture(scope="session")
def chromium_browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**browser_launch_options())
        yield browser
        browser.close()


@pytest.fixture
def page_with_console_errors(chromium_browser, request):
    """A page plus the list of console errors it logged; a screenshot is saved for every test, a trace for a failed one."""
    browser_context = chromium_browser.new_context(viewport={"width": 1440, "height": 900})
    browser_context.tracing.start(screenshots=True, snapshots=True, sources=True)
    page = browser_context.new_page()
    console_errors = []
    page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
    page.on("pageerror", lambda page_error: console_errors.append(str(page_error)))
    yield page, console_errors
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    test_file_name = re.sub(r"[^A-Za-z0-9_-]+", "_", request.node.name).strip("_")
    page.screenshot(path=str(SCREENSHOT_DIR / f"{test_file_name}.png"))
    trace_path = SCREENSHOT_DIR / f"{test_file_name}.trace.zip"
    trace_path.unlink(missing_ok=True)
    browser_context.tracing.stop(path=str(trace_path) if getattr(request.node, "call_failed", True) else None)
    browser_context.close()
