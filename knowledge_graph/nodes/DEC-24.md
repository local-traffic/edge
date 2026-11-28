---
id: DEC-24
layer: decision
title: Speed and noise as per-bucket histograms with fixed 5 km/h and 5 dB(A) bins, in report/1.0
attributes:
  status: approved
  author: llm
  review: pending
  component:
  - edge_server_interface
  - speed
  - noise
links:
- to: SR-70
  type: decides
- to: SR-71
  type: decides
---
Still counts only, no per-vehicle data ([[DEC-6]]). Fixed bins add up across buckets and devices. Each
histogram is optional, because not every device can measure speed or noise. No devices were in the
field yet, so `report/1.0` changed in place.
Rejected: a `/v2/` endpoint or `report/1.1` (compatibility nobody needs yet), averages per bucket (can't
be combined into a distribution), per-vehicle speeds (privacy, volume).
