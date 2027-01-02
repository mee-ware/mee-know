---
type: Note
title: Token expiry
description: access and refresh token lifetimes
status: stable
tags: [auth,tokens,rotation]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
verified:
  - {by: human:reviewer, at: 2026-12-20T10:00:00Z}
---

# Token expiry

Access tokens live twenty minutes and refresh tokens live fourteen days. Reusing a refresh token triggers rotation and invalidates the old one.
