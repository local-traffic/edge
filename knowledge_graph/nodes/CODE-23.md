---
id: CODE-23
layer: code
title: pyinfra monitor and environment tasks
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - monitoring
  - deployment
links:
- to: SD-17
  type: implements
sources:
- code:repo:pyinfra/monitor.py
- code:repo:pyinfra/modules/common.py#health_check
- code:repo:pyinfra/tasks/deploy_tasks.py#setup_virtualenv
- code:repo:pyinfra/tasks/deploy_tasks.py#install_system_packages
---

