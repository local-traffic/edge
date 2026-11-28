---
id: CODE-27
layer: code
title: 'Server accounts: session, account API, deletion, providers'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - accounts
links:
- to: SD-24
  type: implements
sources:
- code:server:accounts/account_api.py#show_session
- code:server:accounts/account_deletion.py#delete_account_with_all_data
- code:server:accounts/provider_apps.py#ConfiguredProvidersAdapter
---

