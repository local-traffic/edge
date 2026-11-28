---
id: CODE-20
layer: code
title: OpenCVVideoSource and PiCameraVideoSource
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - camera
links:
- to: SD-19
  type: implements
sources:
- code:repo:backend/video_source.py#OpenCVVideoSource
- code:repo:backend/video_source.py#PiCameraVideoSource.set_af_window
- code:repo:backend/video_source.py#PiCameraVideoSource.reset_af_window
- code:repo:main.py#main
---

