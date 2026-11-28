---
id: TEST-19
layer: test
title: Server reporting tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_api
  - edge_server_interface
links:
- to: SR-60
  type: verifies
- to: SR-61
  type: verifies
- to: SR-62
  type: verifies
- to: SR-63
  type: verifies
- to: SR-64
  type: verifies
- to: SR-65
  type: verifies
- to: SR-67
  type: verifies
- to: SR-68
  type: verifies
- to: SR-59
  type: verifies
- to: SR-81
  type: verifies
- to: SR-66
  type: verifies
- to: SR-70
  type: verifies
- to: SR-71
  type: verifies
- to: SR-89
  type: verifies
sources:
- code:server:tests/reporting/test_pairing.py
- code:server:tests/reporting/test_signed_requests.py
- code:server:tests/reporting/test_zone_sets.py
- code:server:tests/reporting/test_buckets.py
- code:server:tests/reporting/test_snapshots.py
- code:server:tests/reporting/test_contract_fixtures.py
---

