import base64
import json
import re
import time
from urllib.parse import parse_qs, urlparse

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
    expect(latest_first_checkbox).to_be_checked()
    latest_first_checkbox.uncheck()
    expect(latest_first_checkbox).not_to_be_checked()


ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")
STORED_DETECTION = {"index": 0, "id": "134736.224041", "dir": "20261103-Main", "class_name": "car",
                    "zone_name": "Main", "event_type": "line_cross"}
STORED_DETECTION_METADATA = {
    "event": {"type": "line_cross", "zone_name": "Main", "timestamp_unix": 10.12, "direction": "in"},
    "object": {"class_name": "car", "confidence": 0.9, "tracker_id": 7, "bounding_box": [40, 40, 60, 60]},
    "frame": {"width": 100, "height": 100},
    "trajectory": {"point_count": 3, "is_complete": True, "points": [
        {"x": 20, "y": 50, "t": 10.0, "box": [10, 40, 30, 60], "class": "truck", "conf": 0.5},
        {"x": 50, "y": 50, "t": 10.1, "box": [40, 40, 60, 60], "class": "car", "conf": 0.9},
        {"x": 80, "y": 50, "t": 10.2, "box": [70, 40, 90, 60], "class": "car", "conf": 0.8},
    ]},
}


def serve_stored_detections(page, detection_count=1):
    stored_detections = [{**STORED_DETECTION, "index": index, "id": f"13473{index}.224041"} for index in range(detection_count)]
    stored_detection_ids = [f"{detection['dir']}/{detection['id']}" for detection in stored_detections]

    def fulfill_detections(route):
        wanted_detection_id = parse_qs(urlparse(route.request.url).query).get("detection", [None])[0]
        route.fulfill(json={
            "detections": stored_detections, "total": detection_count, "classes": ["car"], "zones": ["Main"],
            "event_types": [], "position": stored_detection_ids.index(wanted_detection_id)
            if wanted_detection_id in stored_detection_ids else None})

    page.route(re.compile(r"/api/detections\?"), fulfill_detections)
    page.route(re.compile(r"/api/detections/metadata/\d+$"),
               lambda route: route.fulfill(body=json.dumps(STORED_DETECTION_METADATA), content_type="application/json"))
    page.route(re.compile(r"/api/(image|thumbnail)/\d+"),
               lambda route: route.fulfill(body=ONE_PIXEL_PNG, content_type="image/png"))


def test_detection_shows_its_track_frame_by_frame(app_url, page_with_console_errors):
    page, console_errors = page_with_console_errors
    serve_stored_detections(page)
    page.goto(app_url + "/detections")

    expect(page.get_by_test_id("detection-direction")).to_have_text("IN", timeout=10000)
    expect(page.get_by_label("Show track")).to_be_checked()
    track_panel = page.get_by_test_id("track-panel")
    expect(track_panel).to_contain_text("Frame 2 / 3 · car 0.9", timeout=10000)
    expect(track_panel).to_contain_text("Whole track")
    expect(track_panel).to_contain_text("truck: 1 frames")
    track_overlay = page.get_by_test_id("track-overlay")
    expect(track_overlay.locator("circle")).to_have_count(3)
    expect(track_overlay.locator("text")).to_have_text("car 0.9")

    page.locator("#track-frame-slider [role=slider]").press("Home")
    expect(track_panel).to_contain_text("Frame 1 / 3 · truck 0.5")
    expect(track_overlay.locator("text")).to_have_text("truck 0.5")

    page.get_by_label("Show track").uncheck()
    expect(track_overlay).to_have_count(0)
    expect(track_panel).to_be_visible()
    expect(page.locator("#track-frame-slider")).to_have_class(re.compile(r"\bp-disabled\b"))
    assert console_errors == []


def test_event_time_links_to_its_stored_detection(app_url, page_with_console_errors):
    page, console_errors = page_with_console_errors
    serve_stored_detections(page, detection_count=3)
    live_event = {"timestamp": 1.0, "zone_name": "Main", "event_type": "line_cross", "class_name": "car",
                  "speed": {"is_valid": False}, "noise": {}}
    page.route(re.compile(r"/api/events\?"), lambda route: route.fulfill(json={"events": [
        {**live_event, "time_str": "13:47:31", "stored_detection_id": "20261103-Main/134731.224041"},
        {**live_event, "time_str": "13:47:35", "stored_detection_id": None},
    ]}))
    page.goto(app_url + "/stream")

    expect(page.get_by_role("link", name="13:47:35")).to_have_count(0)
    expect(page.get_by_text("13:47:35", exact=True)).to_be_visible(timeout=10000)
    page.get_by_role("link", name="13:47:31").click()

    expect(page).to_have_url(re.compile(r"/detections\?detection="))
    expect(page.get_by_text("2 / 3", exact=True)).to_be_visible(timeout=10000)
    assert console_errors == []


def test_clicking_a_thumbnail_moves_the_detection_counter(app_url, page_with_console_errors):
    page, console_errors = page_with_console_errors
    serve_stored_detections(page, detection_count=3)
    page.goto(app_url + "/detections")
    expect(page.get_by_text("1 / 3", exact=True)).to_be_visible(timeout=10000)

    page.get_by_role("img", name="car").nth(2).click()

    expect(page.get_by_text("3 / 3", exact=True)).to_be_visible()
    assert console_errors == []


def test_detections_page_address_names_the_shown_detection(app_url, page_with_console_errors):
    page, console_errors = page_with_console_errors
    serve_stored_detections(page, detection_count=3)
    page.goto(app_url + "/detections")
    expect(page).to_have_url(re.compile(r"/detections\?detection=20261103-Main(/|%2F)134730\.224041$"), timeout=10000)

    page.get_by_role("img", name="car").nth(2).click()
    expect(page).to_have_url(re.compile(r"detection=20261103-Main(/|%2F)134732\.224041$"))
    page.get_by_role("button", name="Previous").click()
    expect(page).to_have_url(re.compile(r"detection=20261103-Main(/|%2F)134731\.224041$"))

    page.goto(page.url)
    expect(page.get_by_text("2 / 3", exact=True)).to_be_visible(timeout=10000)
    expect(page).to_have_url(re.compile(r"detection=20261103-Main(/|%2F)134731\.224041$"))
    assert console_errors == []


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


def test_live_view_event_feed_connects_without_warning(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    with page.expect_response(lambda response: "/api/events/stream" in response.url) as event_stream_response:
        page.goto(app_url + "/stream")

    assert event_stream_response.value.ok
    expect(page.get_by_text("Recent Events")).to_be_visible()
    expect(page.get_by_text("Event stream disconnected")).to_have_count(0)


def test_live_view_warns_when_event_stream_is_down(app_url, page_with_console_errors):
    page, _ = page_with_console_errors
    page.route("**/api/events/stream", lambda route: route.abort())

    page.goto(app_url + "/stream")

    expect(page.get_by_text("Event stream disconnected")).to_be_visible(timeout=5000)


def test_server_page_shows_an_unpaired_device_and_pairing_errors(app_url, page_with_console_errors):
    page, _ = page_with_console_errors
    page.goto(app_url + "/server")

    expect(page.get_by_test_id("server-status")).to_have_text("Not paired", timeout=10000)
    expect(page.get_by_test_id("pairing-hint")).to_contain_text("Add device")
    page.get_by_test_id("pairing-link").fill("http://127.0.0.1:9/pair/K7M4-Q2XP")
    page.get_by_role("button", name="Pair").click()

    expect(page.get_by_test_id("pairing-error")).to_contain_text("server not reachable", timeout=15000)
