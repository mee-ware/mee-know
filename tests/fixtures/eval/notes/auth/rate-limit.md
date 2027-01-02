---
type: Note
title: Login rate limit
description: attempts per minute and backoff
status: stable
tags: [auth,login,backoff]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
---

# Login rate limit

Login allows five attempts per minute per ip address. Further attempts get an exponential backoff and a short lockout.
