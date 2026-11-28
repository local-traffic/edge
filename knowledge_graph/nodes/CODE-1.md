---
id: CODE-1
layer: code
title: Entry point and processing loop
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - detection
links:
- to: SD-1
  type: implements
sources:
- code:repo:main.py#main
- code:repo:backend/processing.py#setup_pipeline
- code:repo:backend/processing.py#process_frame
- code:repo:backend/processing.py#run_processing_loop
- code:repo:backend/processing.py#ProcessingConfig
- code:repo:backend/video_source.py#BaseVideoSource
---

