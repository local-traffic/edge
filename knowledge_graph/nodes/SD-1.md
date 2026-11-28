---
id: SD-1
layer: design
title: One processing loop for PC and Raspberry Pi
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - detection
links:
- to: SR-7
  type: satisfies
- to: SR-6
  type: satisfies
- to: SR-38
  type: satisfies
---
Video source → detector → tracker → moving-object filter → zones → event manager → listeners, with a
ring buffer feeding the clip writer. `ProcessingConfig` (with `PCConfig` / `RPiConfig` defaults) is
built from the command line.
