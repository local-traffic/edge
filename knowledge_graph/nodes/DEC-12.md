---
id: DEC-12
layer: decision
title: AGPL-3.0 as long as YOLOv8 and boxmot are used
attributes:
  author: llm
  review: pending
  status: proposed
  component:
  - detection
links:
- to: SR-6
  type: decides
---
Recommendation of the license analysis: Ultralytics and boxmot are AGPL-3.0, so the edge application is
effectively AGPL; permissive alternatives exist (RF-DETR, ByteTrack from `trackers`). Not decided yet;
a CLA is needed before the first external pull request if relicensing should stay possible.
