---
id: TEST-17
layer: test
title: Fresh-install test image in Docker on the Pi (manual)
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - deployment
links:
- to: SR-26
  type: verifies
- to: SR-40
  type: verifies
sources:
- code:repo:pyinfra/inventory_docker.py
- code:repo:pyinfra/tasks/docker_image_tasks.py
- code:repo:pyinfra/docker/run_test_container.sh
---
`install_environment.py` against a Raspberry Pi OS lookalike container, committed as `local-traffic:test`.
