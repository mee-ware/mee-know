---
title: The test loop: start once, run the browser script many times
description: One test WordPress on its own dedicated port started as a service, then only the browser script is relaunched until it passes in both languages.
aliases: [Playwright, test loop, calendar test, restart, port]
---

# The test loop: start once, run the browser script many times

- Start the WordPress Playground once on its own dedicated port, as a user service with a reset option; test instances for other features use other ports.
- After the Ready line in the log, run the browser script against the local address.
- If a line fails, fix the code or the script and relaunch only the script, without restarting the test instance.
- Check both the Italian and the English interface (month names, day names, today, clear, date placeholder).
- When done, stop the instance and kill the process on its port.
