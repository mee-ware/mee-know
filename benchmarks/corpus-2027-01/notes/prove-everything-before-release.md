---
title: Test everything before going to production
description: A release goes out only after the full tour is green and the owner has tried it.
aliases: [deploy, release, production, staging, testing before release]
---

# Test everything before going to production

- First test everything; only if it is perfect does it go to production. "A safe deploy" is not a test environment: it is the real server from which customers download updates.
- The order is: try the behaviour on a test WordPress instance or on staging until it is right; let the owner try it himself; touch the distribution server only after his explicit yes.
- Green tests are not enough: before publishing, walk the whole tour, pages open, buttons clicked, phone view checked. Publish only if it is perfect.
- Do not propose the deploy as the routine next step right after a fix: wait for the owner to say it is fine, or show him how to try it himself.
- Before calling something a defect, look for its history in the notes and the history: a behaviour chosen on purpose is not a bug. Look at the real page before explaining a cause.

Why: a release "to try in production" hands a real customer a defect nobody has seen yet.
