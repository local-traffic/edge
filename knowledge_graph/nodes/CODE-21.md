---
id: CODE-21
layer: code
title: Frame timing metrics and the rolling average behind /metrics
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - monitoring
links:
- to: SD-1
  type: implements
- to: SD-10
  type: implements
sources:
- code:repo:backend/processing.py#FrameTimingMetrics
- code:repo:backend/web_streamer.py#MetricsTracker
- code:repo:frontend/src/components/stream/PerformanceMetrics.vue
---

