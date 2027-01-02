---
title: Plugin check with zero errors before every upload
description: Before uploading a plugin, the official plugin check must report zero errors; read and report the warnings and note which archive was checked.
aliases: [Plugin Check, upload, zero errors, warnings, verification]
---

# Plugin check with zero errors before every upload

- Before every upload, run the plugin check on the exact archive that will be uploaded. It must report zero errors.
- Read and report the warnings, and note which version and which archive were checked.
- The check runs locally with the verification tool and a local WordPress on SQLite. If it says not tried, fall back to the online test instance.
- Never publish or submit anything through that tool: only verify.
- Do not bypass it with Docker or other local setups, and do not substitute an online browser session unless the local run could not be done.

Why: the plugin check before upload is mandatory and the rule is zero errors.
