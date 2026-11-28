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
sources:
- code:repo:tests/ui/test_web_ui.py#test_live_view_event_feed_is_connected
- code:repo:tests/ui/test_web_ui.py#test_save_clip_saves_the_ring_buffer
- code:repo:tests/ui/test_web_ui.py#test_server_page_shows_an_unpaired_device_and_pairing_errors
---

