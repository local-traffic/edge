---
id: DEC-11
layer: decision
title: The edge UI has no login during the test phase
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - web_ui
  - server_reporting
links:
- to: SR-24
  type: decides
---
Anyone who reaches the UI on the LAN or the tailnet can pair or unpair; the UI must not be exposed to the internet. A login is a separate topic.
