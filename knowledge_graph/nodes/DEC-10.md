---
id: DEC-10
layer: decision
title: Zones are identified by name only
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - zones
  - server_reporting
  - server_api
links:
- to: SR-14
  type: decides
- to: SR-20
  type: decides
- to: SR-89
  type: decides
---
As in `traffic_events.zone_name`, no schema change; ids exist only on the server. A rename starts a new
history, the old one stays under the old name; the owner merges them on the website. Any guess (rename
vs. new zone) can be wrong, a merge by the owner can't.
Rejected: zone UUIDs on the device (not stable today, lost with the zone file anyway), automatic rename
matching.
