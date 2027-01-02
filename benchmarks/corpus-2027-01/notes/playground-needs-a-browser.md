---
title: The test WordPress is checked with a browser, never curl
description: curl sees only a redirect from the test instance and looks like a broken page; pages must be opened with a real browser client.
aliases: [curl, 302, browser, test instance, redirect]
---

# The test WordPress is checked with a browser, never curl

- To test a plugin on the WordPress Playground, pages are opened with a browser, not with curl.
- curl sees only a redirect to the site root and it looks as if the page does not answer: it is not the plugin, the test server wants a real client.
- The working recipe: start the test instance with a blueprint file that installs themes, sets options, writes a small plugin and creates the page with the shortcode; to change theme, activate it from the admin and reload the page; verify by opening the page in the browser and reading that the widget appears.

Why: a long time and many tokens were lost testing with curl instead of the browser.
