import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.ui

PAGE_PATHS = ["/stream", "/detections", "/tracks", "/statistics", "/calibration"]


@pytest.mark.parametrize("page_path", PAGE_PATHS)
def test_page_loads_without_console_errors(app_url, page_with_console_errors, page_path):
    page, console_errors = page_with_console_errors

    page.goto(app_url + page_path)
    page.wait_for_timeout(2000)

    expect(page.locator(".layout-sidebar")).to_be_visible()
    assert console_errors == []


def test_live_view_lists_zones_from_config(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/stream")

    expect(page.get_by_text("Main Crossing").first).to_be_visible(timeout=10000)


def test_live_view_shows_the_video_stream(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/stream")

    video_feed_image = page.locator("img[src*='video_feed']").first
    expect(video_feed_image).to_be_visible(timeout=10000)
    page.wait_for_function("image => image.naturalWidth > 0", arg=video_feed_image.element_handle(), timeout=10000)


def test_save_clip_saves_the_ring_buffer(app_url, page_with_console_errors):
    page, _ = page_with_console_errors
    page.goto(app_url + "/stream")
    page.wait_for_timeout(3000)

    page.get_by_role("button", name="Save Clip").click()

    expect(page.get_by_text("Saved").first).to_be_visible(timeout=15000)


def test_live_view_event_feed_is_connected(app_url, page_with_console_errors):
    page, _ = page_with_console_errors

    page.goto(app_url + "/stream")

    expect(page.get_by_text("Live", exact=True)).to_be_visible(timeout=5000)
