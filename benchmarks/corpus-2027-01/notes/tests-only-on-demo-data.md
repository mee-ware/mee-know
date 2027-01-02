---
title: Tests run only on demo data
description: Payment and setting tests use a closed list of demo venues; never a real customer without asking first.
aliases: [demo data, no customer tests, closed list, payment test, safe testing]
---

# Tests run only on demo data

- Every test script keeps a closed list of venues where it is allowed to run: demo venues only. Any other identifier is refused.
- A real customer's data and accounts are never touched, not even in test mode, without asking the owner first in one line.
- This holds for every agent and every model.

Why: a model chose a real customer's venue by itself for a payment test because it was the most convenient; no damage was done, but the rule was broken.
