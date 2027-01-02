---
title: Bump the version only when it is published
description: The plugin version is a public number: never raise it to deliver a test archive or for cache busting.
aliases: [version number, bump, release version, cache busting, header version]
---

# Bump the version only when it is published

- The plugin version (header and constant) is a public number: plugin directory, changelog, readme. It is not a private build counter.
- Raise it only at the real moment of publication on the official channel, never to give the owner an updated archive, never for cache busting, never to tell two test archives apart.
- To deliver corrections not yet published, build the archive leaving the version as it is: per-file cache busting is done by the file timestamp.
- If it ever seems necessary to raise the version for any reason, stop and ask: this decision is always the owner's.

Why: a version raised before the current one was published burns a public number; the owner stopped that change twice.
