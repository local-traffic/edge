---
id: DEC-1
layer: decision
title: Line crossing by segment intersection, not a point-side test per frame
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - zones
links:
- to: SD-4
  type: decides
---
Rejected: supervision's `LineZone`, which compares the side of the box per frame. On a Raspberry Pi at a
low frame rate an object can jump over the line between two frames and is then missed.
