---
title: Compare the live site before rebuilding an archive
description: Before building an archive that installs on a real site, compare the live site's CSS and JS with the repository; a fix living only on the site would be erased.
aliases: [live site, zip, repository drift, installed version, deploy archive]
---

# Compare the live site before rebuilding an archive

- Before building an archive for a live site, download the file from the site and compare it with the repository.
- If they differ, the fix lives only on the site: bring it into the repository first, commit it, then rebuild the archive. Otherwise the new archive restores the old file.
- With a version already installed on customers, the next version goes up.
- A new version of the plugin is installed both on the directory and on the live site, so site and repository do not drift apart; changes are made in the plugin version, not by adding CSS to the site.

Why: a fix made on the site but not in the repository came back broken after installing a newly built archive.
