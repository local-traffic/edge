---
id: TEST-13
layer: test
title: Report sender tests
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
- to: SR-22
  type: verifies
- to: CODE-16
  type: verifies
sources:
- code:repo:tests/test_report_sender.py#test_closed_window_is_sent_with_its_counts_and_zone_set
- code:repo:tests/test_report_sender.py#test_send_offset_is_stable_and_spread_over_the_whole_interval
- code:repo:tests/test_report_sender.py#test_undelivered_bucket_is_dropped_after_the_retry_time
- code:repo:tests/test_report_sender.py#test_revoked_device_stops_sending_and_keeps_its_queue
---
