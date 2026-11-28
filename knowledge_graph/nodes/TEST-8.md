---
id: TEST-8
layer: test
title: 'Processing tests: clip buffer and server reporting setup'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - recording
  - server_reporting
links:
- to: SR-17
  type: verifies
- to: SR-28
  type: verifies
- to: CODE-12
  type: verifies
- to: SR-137
  type: verifies
sources:
- code:repo:tests/test_processing.py#test_pre_event_buffer_holds_buffer_size_seconds_at_source_fps
- code:repo:tests/test_processing.py#test_event_clips_are_written_at_source_fps
- code:repo:tests/test_processing.py#test_clip_buffer_holds_thirty_seconds_at_source_fps
- code:repo:tests/test_processing.py#test_server_reporting_keeps_its_link_next_to_the_zone_config
---

