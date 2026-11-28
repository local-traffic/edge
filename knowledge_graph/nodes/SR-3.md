---
id: SR-3
layer: system_requirement
title: A polygon zone reports zone_enter once per track entering it
parent: SR-122
attributes:
  author: llm
  review: pending
  status: implemented
  priority: should
  component:
  - zones
links:
- to: UR-2
  type: refines
---
A tracked object whose anchor enters the polygon (supervision `PolygonZone.trigger`) produces one
`zone_enter`. `zone_exit` is **not** emitted, see [[SR-29]]; README and CLAUDE.md say it is.
