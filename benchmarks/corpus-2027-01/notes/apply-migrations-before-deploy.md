---
title: Apply database migrations before deploying code that needs them
description: Deploying code does not apply migrations; a column read by a new route must exist in the database first.
aliases: [migration, deploy, database, columns, 404, information schema]
---

# Apply database migrations before deploying code that needs them

- Deploying brings the code, not the migrations. Before a deploy that touches routes reading new columns, apply the migration to the database and verify the columns exist by querying the schema catalogue.
- Migrations are idempotent (create only if not exists), so applying twice is safe.
- When the server does not confirm an operation, the panel must show an error, not "done".
- A check that lists repository migrations missing in production is a good guard to add.

Why: a feature had been online for days reading columns that had never been created in production, and confirm, cancel and no-show from the panel and phone were broken for every venue while the panel said "done".
