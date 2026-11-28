---
id: SR-7
layer: system_requirement
title: Real-time detection on a Raspberry Pi 5 with the Hailo-8L
parent: SR-121
attributes:
  author: llm
  review: pending
  status: implemented
  priority: must
  component:
  - detection
  - deployment
links:
- to: UR-9
  type: refines
---
YOLOv8n at 1280x720 runs at about 51 fps with Hailo (NCNN 10 fps, PyTorch 5 fps on the CPU).
