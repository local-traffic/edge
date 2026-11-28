---
id: CODE-22
layer: code
title: Track Visualizer page and track history
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - tracking
  - web_ui
links:
- to: SD-10
  type: implements
- to: SD-8
  type: implements
sources:
- code:repo:frontend/src/views/TrackVisualizer.vue
- code:repo:backend/track_manager.py#TrackManager.get_tracks
- code:repo:backend/track_manager.py#TrackManager.set_history_length
---

