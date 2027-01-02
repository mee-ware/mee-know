---
title: Start the test WordPress once and keep it running
description: One running test instance per plugin, tested with the browser script against it; restart only for the final clean run.
aliases: [Playground, test loop, blueprint, launchctl, test server]
---

# Start the test WordPress once and keep it running

- Start the WordPress Playground once with its blueprint (which creates the test site or page) and wait for the Ready line in the log, usually twenty to thirty seconds.
- Keep it running between commands. In a command shell, background ampersand and nohup die when the command ends: launch it as a user service (launchctl submit) with the output in a log, or use one single script that starts it, waits for Ready and runs every pass inside. Stop it with the matching remove command and by killing the process on its port.
- Then run only the automated browser script (Playwright) against the running address: a pass takes seconds. The plugin is mounted from its folder, so changes to PHP, JS and CSS are active at once without restarting.
- The blueprint seed must be idempotent (create only if empty), so repeated passes start from the same state.
- When a pass is red, read the FAILED line and fix the code, or the test if the test is wrong. Do not write new debug scripts that redo login and site creation: read what the test already prints.
- Only at the end, for the definitive clean run, launch the full test script once with the reset option, which wipes the database.
- One port and one instance per plugin: two instances on the same plugin never run together, because reset deletes the database folder.
- Do not test it with curl: use the browser.

Why: restarting the test instance at every attempt cost half a minute per pass, and a free model lost half an hour on a test that takes seconds.
