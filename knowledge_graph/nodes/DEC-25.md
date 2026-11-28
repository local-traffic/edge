---
id: DEC-25
layer: decision
title: A device token per device and reports summed in memory, not signed requests built from the database
attributes:
  status: approved
  author: llm
  review: pending
  component:
  - server_reporting
  - server_api
links:
- to: SD-14
  type: decides
- to: SR-61
  type: decides
- to: SD-15
  type: decides
- to: SR-21
  type: decides
---
Decided with the user 2026-11-28. Pairing answers a random token; the server keeps its sha256, the device keeps the
token (mode 600) and sends it as `Authorization: Bearer` over HTTPS. The edge sums events into windows as they are
dispatched and keeps undelivered buckets in memory for a limited time; zone sets go inside the buckets request. One
shared send interval with a per-device slot spread over it; buckets stay 5 minutes everywhere.
Rejected: Ed25519 signatures ([[DEC-7]]): two signing paths and a key file for re-verifying stored reports, which
nobody needs for a few owner devices. Building buckets from `traffic_events` with a second SQLite queue table:
duplicated the event store and lost the observed seconds on a restart. A separate `zones` endpoint with a 409
resend loop. Per-device bucket durations: views across devices would fall back to the coarsest one.
