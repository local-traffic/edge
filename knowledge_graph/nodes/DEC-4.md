---
id: DEC-4
layer: decision
title: One external tracker for every detector; ByteTrack from the trackers package
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - tracking
links:
- to: SD-3
  type: decides
---
Tracking runs outside the detectors, so every model is tracked the same way (the YOLO wrapper uses
`predict`, not Ultralytics `track`). supervision 0.31 removed `sv.ByteTrack` and a fresh Pi venv crashed
(2026-10-27), so ByteTrack now comes from Roboflow's `trackers` (Apache-2.0). Its defaults differ, so every
parameter is set to reproduce the former behaviour (activation at `track_thresh + 0.1`, IoU threshold
`1 - match_thresh`, confirmed at once); unconfirmed tracks (`tracker_id -1`) are dropped. OC-SORT stays on
boxmot. Counts on the test videos after the switch: cars_2 the same, biker in 1 / out 2 → out 2.
