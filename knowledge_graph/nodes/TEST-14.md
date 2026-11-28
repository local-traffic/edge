---
id: TEST-14
layer: test
title: Server end-to-end script (edge against a local server)
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_reporting
links:
- to: SR-20
  type: verifies
- to: SR-18
  type: verifies
- to: SR-59
  type: verifies
sources:
- code:repo:scripts/server_e2e.py#compare_buckets_with_local_events
---
Pairs a local edge with a local server and compares the server's buckets with the local events.
