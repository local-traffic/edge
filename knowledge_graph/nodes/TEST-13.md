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
- code:repo:tests/test_report_sender.py#test_window_without_fresh_frames_is_not_reported
- code:repo:tests/test_report_sender.py#test_buckets_wait_while_the_server_is_unreachable
- code:repo:tests/test_report_sender.py#test_revoked_device_stops_sending_and_keeps_its_buckets
- code:repo:tests/test_report_sender.py#test_zone_set_is_sent_first_then_a_snapshot
---

