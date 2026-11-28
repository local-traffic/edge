---
id: TEST-6
layer: test
title: Video pipeline tests against hand counts (slow)
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - test_harness
links:
- to: SR-27
  type: verifies
- to: SR-1
  type: verifies
sources:
- code:repo:tests/test_video_pipeline.py#test_counts_match_hand_counted_expectations
- code:repo:tests/test_video_pipeline.py#test_pipeline_runs_video_without_frame_errors
---

