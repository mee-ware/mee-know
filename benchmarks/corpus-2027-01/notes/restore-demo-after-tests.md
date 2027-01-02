---
title: Put the demo back after every test
description: A test that changes a demo venue's setting (language, permissions, plan) notes the value first, restores it after, and checks the database.
aliases: [demo restore, clean up after test, language reset, test hygiene]
---

# Put the demo back after every test

- Before the test, note the current value; after the test, put it back and check it with a query on the database.
- This covers language, permissions and plan of the demo venues.

Why: a demo venue was left in another language after screenshots and the confirmation email reached the owner in that language; a wrong language looks like a product defect.
