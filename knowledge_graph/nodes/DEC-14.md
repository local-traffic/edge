---
id: DEC-14
layer: decision
title: Django, Django Ninja and django-allauth
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - server_api
links:
- to: SD-24
  type: decides
- to: SD-27
  type: decides
---
Admin for the manual verification and OAuth with account deletion come ready-made; Ninja gives typed, versioned endpoints. Rejected - FastAPI (auth and admin by hand), self-hosted Supabase (about 10 containers, awkward signature checks).
