---
id: CODE-15
layer: code
title: ServerLink and its Flask routes
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_reporting
links:
- to: SD-14
  type: implements
sources:
- code:repo:backend/server_report/server_link.py#ServerLink
- code:repo:backend/server_report/server_link.py#build_zone_set
- code:repo:backend/server_report/server_link_api.py#register_server_link_routes
- code:repo:backend/processing.py#setup_server_reporting
---

