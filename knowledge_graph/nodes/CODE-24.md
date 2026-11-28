---
id: CODE-24
layer: code
title: 'Server reporting: token authentication, pairing, buckets with zone sets, snapshots, unpairing'
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - server_api
  - edge_server_interface
links:
- to: SD-21
  type: implements
sources:
- code:server:reporting/device_endpoints.py#process_device_report
- code:server:reporting/device_authentication.py#authenticate_device
- code:server:devices/device_tokens.py#hash_device_token
- code:server:reporting/envelope.py#validate_report_body
- code:server:reporting/pairing.py#receive_pair_request
- code:server:reporting/zone_sets.py#activate_zone_set
- code:server:reporting/buckets.py#receive_buckets
- code:server:reporting/snapshots.py#receive_snapshot
- code:server:reporting/unpairing.py#receive_unpair
- code:server:reporting/models.py#ReportRequest
---
