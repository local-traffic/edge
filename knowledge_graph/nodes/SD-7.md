---
id: SD-7
layer: design
title: EventManager queues events per track and dispatches them to listeners
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - events
links:
- to: SR-8
  type: satisfies
- to: SR-10
  type: satisfies
---
Listeners implement `handle_event(event)`; built in are console, SQLite, PostgreSQL, SSE and report.
