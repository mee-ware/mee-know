---
type: Note
title: Blue green deploy
description: two slots and health check switch
status: stable
tags: [deploy,slots,health]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
verified:
  - {by: human:reviewer, at: 2026-12-20T10:00:00Z}
---

# Blue green deploy

Deploy uses two slots, blue and green. Traffic switches only after the health check passes and the previous slot stays ready for rollback.
