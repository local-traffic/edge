---
id: SD-2
layer: design
title: Detector package with a factory and class-id translation
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - detection
links:
- to: SR-6
  type: satisfies
- to: SR-4
  type: satisfies
---
`BaseDetector.predict(image, conf_threshold)` returns `supervision.Detections`; `new_detector` picks the
implementation; 0-based models call `translate_class_ids_to_coco`.
