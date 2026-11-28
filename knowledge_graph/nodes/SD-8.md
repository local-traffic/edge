---
id: SD-8
layer: design
title: Track history with speed from the perspective transform
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - speed
  - tracking
links:
- to: SR-9
  type: satisfies
- to: SR-37
  type: satisfies
---
`TrackManager` keeps track points; `SpeedCalculator` maps them to meters through
`PerspectiveTransformation`, smooths, rejects outliers and estimates the error.
