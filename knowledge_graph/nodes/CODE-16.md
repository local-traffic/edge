---
id: CODE-16
layer: code
title: ServerReportSender, observation log, count buckets, report store
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_reporting
links:
- to: SD-15
  type: implements
sources:
- code:repo:backend/server_report/report_sender.py#ServerReportSender
- code:repo:backend/server_report/observation_log.py#ZoneObservationLog
- code:repo:backend/server_report/count_buckets.py#build_count_buckets
- code:repo:backend/server_report/report_store.py#ReportStore
- code:repo:backend/server_report/camera_feed.py#CameraFeedState
---

