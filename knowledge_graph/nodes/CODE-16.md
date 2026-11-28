---
id: CODE-16
layer: code
title: TrafficBucketAccumulator and ServerReportSender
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
- code:repo:backend/server_report/bucket_accumulator.py#TrafficBucketAccumulator
- code:repo:backend/server_report/bucket_accumulator.py#WindowTally
- code:repo:backend/server_report/report_sender.py#ServerReportSender
- code:repo:backend/server_report/report_sender.py#send_offset_s
---
