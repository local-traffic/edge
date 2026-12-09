import re
import time

import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.ui

API_QUIET_SECONDS = 0.3  # shorter than the fastest poll of the pages (metrics, every 500 ms)
API_ANSWER_TIMEOUT_SECONDS = 15

PAGE_PATHS = ["/stream", "/zones", "/detections", "/tracks", "/statistics", "/calibration", "/server", "/tailscale", "/clips", "/about", "/style-guide"]


def track_api_requests_in_flight(page):
    """Fetch/XHR requests of the page not answered yet, and the time the last one started (the video stream and
    the event stream never finish, so they are not tracked)."""
    api_traffic = {"requests_in_flight": set(), "last_start": time.monotonic()}

    def on_request_started(request):
        if request.resource_type in ("fetch", "xhr"):
            api_traffic["requests_in_flight"].add(request)
            api_traffic["last_start"] = time.monotonic()

    page.on("request", on_request_started)
    page.on("requestfinished", lambda request: api_traffic["requests_in_flight"].discard(request))
    page.on("requestfailed", lambda request: api_traffic["requests_in_flight"].discard(request))
    return api_traffic


def wait_until_api_requests_answered(page, api_traffic):
    """Waits until no API request is in flight and none started for API_QUIET_SECONDS."""
    deadline = time.monotonic() + API_ANSWER_TIMEOUT_SECONDS
    while api_traffic["requests_in_flight"] or time.monotonic() - api_traffic["last_start"] < API_QUIET_SECONDS:
        unanswered_urls = [request.url for request in api_traffic["requests_in_flight"]]
        assert time.monotonic() < deadline, f"API requests unanswered: {unanswered_urls}"
        page.wait_for_timeout(50)  # lets Playwright deliver the request events


@pytest.mark.parametrize("page_path", PAGE_PATHS)
def test_page_loads_without_console_errors(app_url, page_with_console_errors, page_path):
    page, console_errors = page_with_console_errors
    api_traffic = track_api_requests_in_flight(page)

    page.goto(app_url + page_path)
    wait_until_api_requests_answered(page, api_traffic)

    expect(page.locator(".layout-sidebar")).to_be_visible()
    assert console_errors == []


def test_menu_starts_with_pages_and_root_opens_live_view(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/")

    expect(page).to_have_url(app_url + "/stream")
    expect(page.locator(".layout-root-menuitem > .layout-menuitem-root-text")).to_have_text(["Pages", "Setting", "Development", "Other"])
    expect(page.locator(".layout-sidebar a.active-route")).to_have_text("Live View")


def test_about_page_links_the_style_guide_and_sakai(app_url, page_with_console_errors):
    page, _ = page_with_console_errors
    page.goto(app_url + "/")

    page.locator(".layout-sidebar").get_by_role("link", name="About").click()

    expect(page.get_by_test_id("third-party-licences")).to_be_visible()
    expect(page.get_by_role("link", name="Sakai on GitHub")).to_have_attribute("href", "https://github.com/primefaces/sakai-vue")
    page.get_by_role("link", name="Style guide catalog").click()
    expect(page).to_have_url(app_url + "/style-guide")


def test_zones_page_lists_zones_from_config_and_has_the_editing_tools(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/zones")

    expect(page.get_by_text("Main Crossing").first).to_be_visible(timeout=10000)
    expect(page.get_by_role("button", name="New Line")).to_be_visible()
    expect(page.get_by_role("button", name="Draw AF area")).to_be_visible()
    page.goto(app_url + "/stream")
    expect(page.get_by_role("button", name="New Line")).to_have_count(0)


def test_detections_page_shows_how_many_detections_are_kept(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/detections")

    storage_panel = page.get_by_test_id("detection-storage")
    expect(storage_panel.locator("#max-stored-detections")).to_have_value("3000", timeout=10000)
    expect(page.get_by_test_id("effective-max-stored-detections")).to_have_text(re.compile(r"^\d+$"))
    latest_first_checkbox = page.get_by_label("Latest first")
    expect(latest_first_checkbox).not_to_be_checked()
    latest_first_checkbox.check()
    expect(latest_first_checkbox).to_be_checked()


def wait_until_video_shows_a_frame(page):
    video_feed_image = page.locator("img[src*='video_feed']").first
    expect(video_feed_image).to_be_visible(timeout=10000)
    page.wait_for_function("image => image.naturalWidth > 0", arg=video_feed_image.element_handle(), timeout=10000)


def test_live_view_shows_the_video_stream(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/stream")

    wait_until_video_shows_a_frame(page)


def test_video_clips_page_saves_a_downloadable_clip(app_url, page_with_console_errors):
    page, _ = page_with_console_errors
    page.goto(app_url + "/clips")
    wait_until_video_shows_a_frame(page)  # the frames of the video feed are the ones the clip buffer holds

    page.get_by_role("button", name="Save last 10 s").click()

    saved_clip_link = page.get_by_test_id("saved-clips").get_by_role("link").first
    expect(saved_clip_link).to_have_attribute("href", re.compile(r"^/api/clips/clip_.*\.avi$"), timeout=15000)
    expect(page.get_by_role("button", name="Save last 30 s")).to_be_visible()
    expect(page.get_by_role("button", name="Save last 15 s")).to_be_visible()


def test_live_view_event_feed_is_connected(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/stream")

    expect(page.get_by_text("Live", exact=True)).to_be_visible(timeout=5000)


def test_server_page_shows_an_unpaired_device_and_pairing_errors(app_url, page_with_console_errors):
    page, _ = page_with_console_errors
    page.goto(app_url + "/server")

    expect(page.get_by_test_id("server-status")).to_have_text("Not paired", timeout=10000)
    expect(page.get_by_test_id("pairing-hint")).to_contain_text("Add device")
    page.get_by_test_id("pairing-link").fill("http://127.0.0.1:9/pair/K7M4-Q2XP")
    page.get_by_role("button", name="Pair").click()

    expect(page.get_by_test_id("pairing-error")).to_contain_text("server not reachable", timeout=15000)
