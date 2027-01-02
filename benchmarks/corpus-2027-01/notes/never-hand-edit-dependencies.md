---
title: Never patch a dependency by hand
description: A hand edit inside an installed package disappears at the next update; use a permanent patch or a plugin.
aliases: [node_modules, patch, dependency update, patch-package, vendored fix]
---

# Never patch a dependency by hand

- Never edit by hand a file inside an installed package directory: the next update overwrites it. What an update erases is not a fix, it is a debt.
- If the fix must live there, make it a permanent patch (the package manager's patch mechanism or a patch tool) or a plugin that reapplies it.
- Before touching a packaged file, look for the same fix made earlier (backup copies, the project's patch folder, the revision history). If it came back, the last update undid it: fix the mechanism, not the file.
- Every such fix also goes where it runs at each request, so the corrected value stays.

Why: the same defect came back after two days of work because an update restored the original value; the repeated error costs more than a new one.
