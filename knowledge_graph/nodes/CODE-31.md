---
id: CODE-31
layer: code
title: 'Server operations: dev.sh, check.sh, Containerfile'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_operations
links:
- to: SD-28
  type: implements
sources:
- code:server:scripts/dev.sh
- code:server:scripts/check.sh
- code:server:Containerfile
- code:server:api/website_api.py#report_health
---

