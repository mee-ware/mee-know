---
title: Take a fresh captcha token right before sending
description: A Turnstile token must be requested fresh just before the form is sent, not at page load.
aliases: [Turnstile, captcha, token, form, expiry, reset]
---

# Take a fresh captcha token right before sending

- A Turnstile token is requested (reset and wait for the callback) immediately before sending the form, never once at page load or when a step opens.
- Why: the provider rejects a token that was already used or is older than five minutes. If the token is taken at page load, a user who takes a few minutes to fill the form gets a server error with no visible explanation.
- Before writing any new captcha integration, search the code for the reset call and read how it is already done elsewhere in the project.
- The right pattern: just before building the send request, reset the widget and poll every 100 to 150 milliseconds (timeout about six seconds) until the callback fills a new token; only then send.

Why: the same defect appeared twice because the existing pattern had not been looked up the first time.
