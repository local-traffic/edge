---
id: SR-4
layer: system_requirement
title: Every detector reports COCO 1-based class ids
parent: SR-121
attributes:
  author: llm
  review: pending
  status: implemented
  priority: must
  component:
  - detection
links:
- to: UR-1
  type: refines
---
YOLO, Hailo and NCNN outputs (0-based) are translated, RF-DETR outputs (already 1-based) are not, so
car, truck, bus, motorcycle, bicycle and person have the same id and name for every detector.
