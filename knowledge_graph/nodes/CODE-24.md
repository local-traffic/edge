---
id: CODE-24
layer: code
title: 'Server reporting: signed endpoints, pairing, zone sets, buckets, snapshots, unpairing'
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
- code:server:reporting/signed_endpoints.py#process_signed_report
- code:server:reporting/device_authentication.py#authenticate_device
- code:server:reporting/envelope.py#validate_report_body
- code:server:reporting/pairing.py#receive_pair_request
- code:server:reporting/zone_sets.py#receive_zone_set
- code:server:reporting/buckets.py#receive_buckets
- code:server:reporting/snapshots.py#receive_snapshot
- code:server:reporting/unpairing.py#receive_unpair
- code:server:reporting/models.py#ReportRequest
---

