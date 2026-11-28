---
id: SR-8
layer: system_requirement
title: Zone events are dispatched when their track ends, with its final speed
parent: SR-122
attributes:
  author: llm
  component:
  - events
  priority: must
  review: accepted
  status: implemented
links:
- to: UR-3
  type: refines
- to: UR-1
  type: refines
---
Zones queue their events per track. A track completes when the `TrackManager` has not seen it for 2sec (30
frames in 15f/s); its events are then dispatched to every listener with the final speed measurement. Only
detections that pass the moving filter ([[SR-36]]) reach the `TrackManager`, so events of a
track that never counted as moving wait until stream end, when all pending events are flushed. Typically a parking car.
