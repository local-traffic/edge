---
id: DEC-2
layer: decision
title: Dispatch events when the track ends, not at the crossing
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - events
links:
- to: SD-7
  type: decides
---
Rejected: dispatching at the moment of the crossing. The speed of a track is only known once it ends,
and every listener (database, SSE, report) should see the same final event.
