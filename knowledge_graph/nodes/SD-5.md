---
id: SD-5
layer: design
title: Polygon zone on supervision PolygonZone with the set of ids inside
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - zones
links:
- to: SR-3
  type: satisfies
- to: SR-2
  type: satisfies
---
The ids inside are kept per frame; new ids produce `zone_enter`, ids that left are dropped silently.
