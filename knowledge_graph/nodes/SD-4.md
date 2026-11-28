---
id: SD-4
layer: design
title: Line zone by segment intersection of consecutive positions
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - zones
links:
- to: SR-1
  type: satisfies
- to: SR-2
  type: satisfies
---
Per tracker id the previous center is kept; the segment previous → current is intersected with the
line, the side of the line gives the direction, crossed ids are remembered to count once.
