---
id: DEC-9
layer: decision
title: Events stored after the settle time are not counted
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - server_reporting
links:
- to: SD-15
  type: decides
---
A bucket is built 60 s after its window, because events are stored when their track completes. Later
events and events lost in a crash before the SQLite flush are not counted, and a bucket is never
corrected; the loss is accepted for a simple, idempotent report.
