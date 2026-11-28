---
id: DEC-15
layer: decision
title: PostgreSQL without TimescaleDB or PostGIS
attributes:
  author: llm
  review: pending
  status: approved
  component:
  - server_api
links:
- to: SD-23
  type: decides
- to: SD-25
  type: decides
---
About 6 M bucket rows a year (20 devices × ~3 zones × 288 windows a day) is small for plain PostgreSQL; TimescaleDB's useful features are under the non-permissive Timescale License. Point-in-polygon for local views is our own ray casting over at most a few hundred points, no shapely. Rejected - SQLite (less room to grow), QuestDB / InfluxDB (a second database for little gain), PostGIS and shapely (a dependency for one function).
