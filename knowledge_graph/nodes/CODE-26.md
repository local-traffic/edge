---
id: CODE-26
layer: code
title: 'Server measurements: count queries and public API'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_api
links:
- to: SD-23
  type: implements
sources:
- code:server:measurements/count_queries.py#counting_point_steps
- code:server:measurements/count_queries.py#sparklines
- code:server:measurements/public_api.py#show_counts
- code:server:measurements/models.py#CountBucket
---

