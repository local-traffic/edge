---
id: TEST-7
layer: test
title: Zone count report tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - test_harness
links:
- to: SR-27
  type: verifies
- to: CODE-19
  type: verifies
sources:
- code:repo:tests/test_zone_count_report.py#test_tolerance_allows_small_differences
- code:repo:tests/test_zone_count_report.py#test_unexpected_class_and_missing_count_are_mismatches
---

