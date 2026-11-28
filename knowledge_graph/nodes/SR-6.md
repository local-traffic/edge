---
id: SR-6
layer: system_requirement
title: 'The detector is selectable: YOLO, RF-DETR, Hailo, NCNN or motion'
parent: SR-121
attributes:
  author: llm
  review: pending
  status: implemented
  priority: must
  component:
  - detection
links:
- to: UR-9
  type: refines
---
`--model_type yolo|rfdetr|hailo|ncnn|motion`. YOLO loads any Ultralytics `.pt`, Hailo a `.hef`, NCNN an
exported model folder (CPU or Vulkan with `--ncnn_vulkan`). RF-DETR always loads RF-DETR Nano and ignores
`--model_path`. `motion` (MOG2 background subtraction, blobs over 800 px²) has no classes: every blob is
class 0, which is not in `COCO_CLASSES`, so zones with `trigger_classes` never count it.
