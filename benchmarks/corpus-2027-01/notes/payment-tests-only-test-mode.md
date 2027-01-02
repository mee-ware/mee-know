---
title: Payment tests only in test mode
description: Every test of payment links, subscriptions and webhooks runs in the provider's test mode, never a real payment, not even a tiny one.
aliases: [test payment, payment provider, test mode, subscription test, webhook]
---

# Payment tests only in test mode

- Tests of payment links, subscriptions, webhooks and new routes run only in the payment provider's test mode, with test keys.
- Never propose a real test payment for a small amount.
- This is separate from the test button the venue owner sees in the panel.

Why: if it works in test mode it works everywhere; paying real money every time is money thrown away.
