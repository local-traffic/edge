---
id: TEST-15
layer: test
title: Tailscale access tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - remote_access
links:
- to: SR-25
  type: verifies
- to: CODE-17
  type: verifies
sources:
- code:repo:tests/test_tailscale_access.py#test_connect_passes_the_key_as_a_private_file_never_as_an_argument
- code:repo:tests/test_tailscale_access.py#test_malformed_auth_key_is_refused_before_running_tailscale
---

