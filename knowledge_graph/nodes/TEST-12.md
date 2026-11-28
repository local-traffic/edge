---
id: TEST-12
layer: test
title: Count bucket, observation log and report store tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_reporting
links:
- to: SR-20
  type: verifies
- to: SR-21
  type: verifies
- to: CODE-16
  type: verifies
sources:
- code:repo:tests/test_server_report.py#test_bucket_sums_crossings_per_direction_and_class
- code:repo:tests/test_server_report.py#test_samples_with_a_stale_frame_add_nothing
- code:repo:tests/test_server_report.py#test_sent_buckets_older_than_a_week_are_deleted
---

