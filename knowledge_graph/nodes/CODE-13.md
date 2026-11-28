---
id: CODE-13
layer: code
title: Snapshot saver
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - recording
links:
- to: SD-12
  type: implements
sources:
- code:repo:backend/snapshot_saver.py#save_snapshot_with_metadata
- code:repo:backend/zones.py#ZoneWrapper.save_snapshot
- code:repo:backend/snapshot_saver.py#summarize_detection_storage
- code:repo:backend/snapshot_saver.py#delete_oldest_detections
- code:repo:frontend/src/components/detector/DetectionStoragePanel.vue
---

