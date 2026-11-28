---
id: CODE-25
layer: code
title: 'Server devices: models, pairing codes, zone lifecycle, merge, owner API'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_api
links:
- to: SD-22
  type: implements
sources:
- code:server:devices/models.py#Device
- code:server:devices/pairing_codes.py#create_pairing_code
- code:server:devices/zone_lifecycle.py#apply_zone_set_activation
- code:server:devices/zone_geometry.py#classify_geometry_change
- code:server:devices/counting_point_merge.py#merge_counting_points
- code:server:devices/counting_point_merge.py#split_zone
- code:server:devices/owner_api.py#place_counting_point
- code:server:devices/public_visibility.py#public_counting_points
- code:server:devices/owner_access.py#owned_device
---

