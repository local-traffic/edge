---
id: CODE-29
layer: code
title: Server website pages
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - website
links:
- to: SD-26
  type: implements
sources:
- code:server:frontend/src/main.js
- code:server:frontend/src/views/FrontPage.vue
- code:server:frontend/src/views/MyDevicesPage.vue
- code:server:frontend/src/views/DevicePage.vue
- code:server:frontend/src/views/AccountPage.vue
- code:server:frontend/src/views/PairingLinkPage.vue
- code:server:frontend/src/components/PlacementEditor.vue
- code:server:api/website_files.py#serve_website
---

