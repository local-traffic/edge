---
id: DEC-3
layer: decision
title: 'One class-id convention: COCO 1-based, translated inside each detector'
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - detection
links:
- to: SD-2
  type: decides
---
YOLO, Hailo and NCNN emit 0-based ids, RF-DETR 1-based. Every 0-based detector translates before
returning (`translate_class_ids_to_coco`; Hailo adds 1 while parsing its NMS output), so `COCO_CLASSES`,
zone `trigger_classes` and listeners need no offsets per model type.
