---
id: CODE-32
layer: code
title: JpegClipBuffer, save_jpeg_clip and the clip routes
attributes:
  status: implemented
  component:
  - recording
  - web_ui
  author: llm
  review: pending
links:
- to: SD-29
  type: implements
sources:
- code:repo:backend/video_utils.py#JpegClipBuffer
- code:repo:backend/video_utils.py#save_jpeg_clip
- code:repo:backend/video_utils.py#list_saved_clip_paths
- code:repo:backend/video_utils.py#delete_clips_beyond_limit
- code:repo:backend/web_streamer.py#WebStreamer._register_clip_routes
- code:repo:frontend/src/views/VideoClips.vue
---

