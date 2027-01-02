---
type: Note
title: Session cache
description: one block cache per session
status: stable
tags: [cache,sessions,block]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
verified:
  - {by: process:nightly/1, at: 2026-12-21T02:00:00Z}
---

# Session cache

Each session keeps its own last block in the session cache, keyed by session id. Two agents on one machine therefore never evict each others block.
