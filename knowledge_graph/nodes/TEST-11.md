---
id: TEST-11
layer: test
title: Server link tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_reporting
links:
- to: SR-18
  type: verifies
- to: SR-19
  type: verifies
- to: SR-23
  type: verifies
- to: CODE-15
  type: verifies
- to: SR-68
  type: verifies
sources:
- code:repo:tests/test_server_link.py#test_pairing_stores_the_device_and_a_private_key_only_the_owner_reads
- code:repo:tests/test_server_link.py#test_envelope_matches_the_server_contract
- code:repo:tests/test_server_link.py#test_reports_never_follow_redirects
- code:repo:tests/test_server_link.py#test_polygon_zones_are_not_reported
---

