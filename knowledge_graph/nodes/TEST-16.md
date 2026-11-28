---
id: TEST-16
layer: test
title: Whole suite on the Pi with Hailo (check.sh --pi)
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - deployment
  - test_harness
links:
- to: SR-6
  type: verifies
- to: SR-27
  type: verifies
- to: SR-40
  type: verifies
sources:
- code:repo:pyinfra/run_tests.py#run_pytest
- code:repo:pyinfra/run_tests.py#restore_hailo_users
---
Runs in a separate test folder; stops the service or test container that holds the Hailo chip and starts it again.
