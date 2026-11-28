---
id: CODE-19
layer: code
title: ZoneCountReport, count_video.py, app.sh, check.sh
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - test_harness
links:
- to: SD-18
  type: implements
- to: SD-20
  type: implements
sources:
- code:repo:backend/events/zone_count_report.py#ZoneCountReport
- code:repo:backend/events/zone_count_report.py#find_count_mismatches
- code:repo:scripts/count_video.py#run_main_headless
- code:repo:scripts/app.sh
- code:repo:scripts/check.sh
---

