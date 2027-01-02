---
type: Note
title: Cache TTL
description: how long cached values live
status: stable
tags: [cache,ttl,invalidation]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
verified:
  - {by: human:reviewer, at: 2026-12-20T10:00:00Z}
---

# Cache TTL

The cache has a five minute ttl and is invalidated after every save. A save never waits for the next expiry tick.
