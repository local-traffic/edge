---
id: CODE-2
layer: code
title: Detector implementations and factory
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - detection
links:
- to: SD-2
  type: implements
sources:
- code:repo:backend/detectors/factory.py#new_detector
- code:repo:backend/detectors/base.py#translate_class_ids_to_coco
- code:repo:backend/detectors/yolo.py#YOLODetector
- code:repo:backend/detectors/rfdetr.py#RFDETRDetector
- code:repo:backend/detectors/hailo.py#HailoDetector
- code:repo:backend/detectors/ncnn.py#NCNNDetector
- code:repo:backend/detectors/motion.py#MotionDetector
---

