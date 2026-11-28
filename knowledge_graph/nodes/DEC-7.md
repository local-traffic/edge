---
id: DEC-7
layer: decision
title: A key per device and signed HTTPS reports, not database access
attributes:
  author: llm
  review: pending
  status: obsolete
  component:
  - server_reporting
  - server_api
---
Outsiders can't report, there are no shared secrets, and the server stores the raw signed bodies so
stored data can be re-verified later. Each pairing creates a fresh Ed25519 key on the Pi; the private
key never leaves it. Replays need no nonce: every bucket has a content key and a resend is a no-op on
the server.
Rejected: the existing `PostgresHandler` writing to a remote database, because every device would hold
the database credentials; API tokens (can't be re-verified, stealable from logs); Pis pushing data into
the GitLab repository (every push starts a Pages build, CI minutes run out, the repository keeps
growing).

Replaced by [[DEC-25]] (2026-11-28): bearer tokens instead of signatures.
