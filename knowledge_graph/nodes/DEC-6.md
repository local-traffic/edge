---
id: DEC-6
layer: decision
title: Report 5-minute count buckets aligned to the clock, never corrected
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - server_reporting
  - server_api
links:
- to: SD-15
  type: decides
- to: SR-63
  type: decides
---
Public data is counts only (GDPR); clock-aligned buckets line up across cameras. Observed seconds let
the server tell an outage from no traffic. Events that arrive late are an accepted loss.
Rejected: uploading every event, which would publish individual road users and grow the server's write
load; revisable buckets (complexity).
