---
type: Note
title: Password reset
description: reset link lifetime and enumeration
status: stable
tags: [auth,reset,link]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
verified:
  - {by: process:nightly/1, at: 2026-12-21T02:00:00Z}
---

# Password reset

A password reset link is valid for thirty minutes and can be used once. The endpoint never says whether an account exists, to avoid user enumeration.
