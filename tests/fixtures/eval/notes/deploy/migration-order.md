---
type: Note
title: Migration order
description: order of schema and worker releases
status: stable
tags: [deploy,migrations,workers]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
verified:
  - {by: process:nightly/1, at: 2026-12-21T02:00:00Z}
---

# Migration order

Schema migrations run before the workers are released. Additive columns come first, and dropping a column waits for the next release.
