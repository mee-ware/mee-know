---
title: Read the installer and the tests before writing
description: A product's README can be stale; the code and its tests say what exists and what works.
aliases: [duplicate, installer, dbDelta, tests, readme stale]
---

# Read the installer and the tests before writing

- Before writing a line on an existing product:
  1. Find where the database tables are created and read the tables it creates.
  2. List the tests and run the ones about that piece: they say what exists better than any document.
  3. Look in the includes folder for the class that already does that work.
  4. Only then decide whether something is really missing, and say it.
- A README or a status file that is old is not proof: the code and the tests are.
- Search tables with the real prefix and in the right database: guessing names in your head finds nothing.

Why: a whole data model was rewritten in another layer while the plugin already had it complete with many passing tests; the work was paid twice.
