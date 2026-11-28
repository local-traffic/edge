---
id: TEST-12
layer: test
title: Bucket accumulator tests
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
- to: SR-135
  type: verifies
sources:
- code:repo:tests/test_server_report.py#test_bucket_sums_crossings_per_direction_and_class_of_its_window
- code:repo:tests/test_server_report.py#test_event_arriving_after_its_window_closed_is_counted_as_late
- code:repo:tests/test_server_report.py#test_observed_seconds_count_each_second_with_a_frame_once
- code:repo:tests/test_server_report.py#test_rename_mid_window_gives_two_partial_buckets_with_their_zone_sets
- code:repo:tests/test_server_report.py#test_classes_that_are_no_road_users_are_reported_as_unknown
---
