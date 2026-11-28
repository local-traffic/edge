---
id: TEST-4
layer: test
title: Event manager tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - events
links:
- to: SR-8
  type: verifies
- to: CODE-7
  type: verifies
sources:
- code:repo:tests/test_event_manager.py#test_finalize_dispatches_only_the_completed_track
- code:repo:tests/test_event_manager.py#test_flush_dispatches_events_of_tracks_still_open_at_stream_end
---

