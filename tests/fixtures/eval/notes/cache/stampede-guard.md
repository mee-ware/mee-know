---
type: Note
title: Cache stampede guard
description: single flight refresh with jitter
status: stable
tags: [cache,lock,jitter]
generated:
  by: process:mee-know/1.9
  at: 2026-12-19T09:00:00Z
---

# Cache stampede guard

A single flight lock per key prevents a cache stampede. Refresh adds two hundred milliseconds of jitter so workers do not wake together.
