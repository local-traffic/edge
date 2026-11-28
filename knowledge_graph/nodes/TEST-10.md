---
id: TEST-10
layer: test
title: Playwright UI tests (--ui)
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - web_ui
links:
- to: SR-13
  type: verifies
- to: SR-17
  type: verifies
- to: SR-24
  type: verifies
- to: CODE-11
  type: verifies
- to: SR-136
  type: verifies
- to: SR-137
  type: verifies
- to: SR-14
  type: verifies
- to: SR-138
  type: verifies
- to: SR-16
  type: verifies
sources:
- code:repo:tests/ui/test_web_ui.py#test_detections_page_shows_how_many_detections_are_kept
- code:repo:tests/ui/test_web_ui.py#test_zones_page_lists_zones_from_config_and_has_the_editing_tools
- code:repo:tests/ui/test_web_ui.py#test_about_page_links_the_style_guide_and_sakai
- code:repo:tests/ui/test_web_ui.py#test_menu_starts_with_pages_and_root_opens_live_view
- code:repo:tests/ui/test_web_ui.py#test_live_view_event_feed_is_connected
- code:repo:tests/ui/test_web_ui.py#test_video_clips_page_saves_a_downloadable_clip
- code:repo:tests/ui/test_web_ui.py#test_server_page_shows_an_unpaired_device_and_pairing_errors
---

