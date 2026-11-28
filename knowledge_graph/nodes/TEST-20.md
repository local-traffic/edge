---
id: TEST-20
layer: test
title: 'Server device tests: removal, zone geometry, zone lifecycle'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_api
links:
- to: SR-66
  type: verifies
- to: SR-90
  type: verifies
- to: SR-89
  type: verifies
- to: SR-82
  type: verifies
- to: SR-111
  type: verifies
- to: SR-62
  type: verifies
- to: SR-76
  type: verifies
- to: SR-81
  type: verifies
sources:
- code:server:tests/devices/test_device_removal.py
- code:server:tests/devices/test_zone_geometry.py
- code:server:tests/devices/test_zone_lifecycle.py
---

