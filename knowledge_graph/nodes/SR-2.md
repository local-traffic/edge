---
id: SR-2
layer: system_requirement
title: Zones count only their trigger classes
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
- to: UR-2
  type: refines
---
A zone with `trigger_classes` ignores tracks of other classes; without the field it counts every class.
The classes are set in the zone file or through the API; the UI has no editor for them.
