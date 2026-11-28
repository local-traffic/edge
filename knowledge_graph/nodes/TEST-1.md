---
id: TEST-1
layer: test
title: Zone tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - zones
links:
- to: SR-1
  type: verifies
- to: SR-2
  type: verifies
- to: SR-3
  type: verifies
- to: CODE-4
  type: verifies
- to: CODE-5
  type: verifies
- to: SR-35
  type: verifies
- to: SR-138
  type: verifies
sources:
- code:repo:tests/test_zones.py#test_large_jump_between_frames_is_still_counted
- code:repo:tests/test_zones.py#test_stored_detections_beyond_the_maximum_are_deleted_oldest_first
- code:repo:tests/test_zones.py#test_track_moving_back_and_forth_is_counted_once
- code:repo:tests/test_zones.py#test_class_outside_trigger_classes_is_not_counted
- code:repo:tests/test_zones.py#test_entering_polygon_queues_one_zone_enter
---

