---
id: SR-1
layer: system_requirement
title: A line zone counts each track once, with direction in or out
parent: SR-122
attributes:
  author: llm
  review: pending
  status: implemented
  priority: must
  component:
  - zones
links:
- to: UR-1
  type: refines
---
A track that crosses a line zone produces one `line_cross` event. Its direction is `in` when it moves
the way of the green "in" arrow drawn across the line `pt1 → pt2` (cross product of line vector and
movement > 0), otherwise `out`. One event per track, also when it moves back and forth or jumps over the
line between two frames at a low frame rate; movement on one side of the line produces no event. A track
that disappears from the detections is forgotten and could count again with the same id.
