---
id: DEC-17
layer: decision
title: Static website over a JSON API; report endpoints as plain views
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - website
  - server_api
links:
- to: SD-26
  type: decides
- to: SD-21
  type: decides
---
Only the API touches the database; signatures need the raw body and a fixed error format, the website API profits from Ninja schemas. Rejected - server-rendered pages, Ninja for both.
