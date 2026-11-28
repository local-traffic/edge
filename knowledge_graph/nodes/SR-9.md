---
id: SR-9
layer: system_requirement
title: Speed from a four-point perspective calibration, with validity and an error estimate
parent: SR-123
attributes:
  author: llm
  review: pending
  status: implemented
  priority: should
  component:
  - speed
links:
- to: UR-3
  type: refines
---
The owner drags 4 corners onto a road rectangle and enters the real lengths of its top, left and bottom
edges (Settings → Camera Perspective, 5×5 grid preview); 3 corners or a missing edge are rejected, the
calibration is saved in the zone file and can be reset. Track points are mapped to meters; segments
faster than 80 m/s are dropped. The speed is the mean of the last 10 segments, the average speed the
straight distance over the time of the track. A speed is `is_valid: false` with a comment only when the
track has fewer than 5 points, the transform fails or no segment is left; otherwise it is valid and
carries `speed_error_pct` (10 % calibration and 0.5 m position error, at most 50 %). The speed is shown on
the box labels in km/h.
