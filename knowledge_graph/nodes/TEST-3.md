---
id: TEST-3
layer: test
title: Tracker tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - tracking
links:
- to: SR-5
  type: verifies
- to: CODE-3
  type: verifies
- to: SR-36
  type: verifies
sources:
- code:repo:tests/test_tracker_utils.py#test_car_moving_slowly_keeps_one_tracker_id
- code:repo:tests/test_tracker_utils.py#test_no_unconfirmed_tracker_ids_reach_the_pipeline
---

