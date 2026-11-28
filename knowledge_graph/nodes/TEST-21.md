---
id: TEST-21
layer: test
title: 'Server website API tests: owner devices, counting points, public API, local views, admin, sign-in'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_api
  - accounts
  - operator_admin
links:
- to: SR-80
  type: verifies
- to: SR-79
  type: verifies
- to: SR-78
  type: verifies
- to: SR-88
  type: verifies
- to: SR-86
  type: verifies
- to: SR-87
  type: verifies
- to: SR-83
  type: verifies
- to: SR-75
  type: verifies
- to: SR-76
  type: verifies
- to: SR-91
  type: verifies
- to: SR-92
  type: verifies
- to: SR-84
  type: verifies
- to: SR-85
  type: verifies
- to: SR-133
  type: verifies
- to: SR-134
  type: verifies
- to: SR-64
  type: verifies
- to: SR-66
  type: verifies
- to: SR-82
  type: verifies
- to: SR-89
  type: verifies
sources:
- code:server:tests/website/test_owner_devices.py
- code:server:tests/website/test_owner_counting_points.py
- code:server:tests/website/test_public_api.py
- code:server:tests/website/test_local_views.py
- code:server:tests/website/test_operator_admin.py
- code:server:tests/website/test_sign_in.py
- code:server:tests/website/test_session_and_files.py
- code:server:tests/test_health.py
---

