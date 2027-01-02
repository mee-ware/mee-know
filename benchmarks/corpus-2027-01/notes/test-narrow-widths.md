---
title: Test the widget in narrow boxes every time
description: Every plugin check tries the widget in narrow columns (two thirds, three hundred pixels, two hundred eighty, phone) as well as wide screens.
aliases: [narrow box, responsive, mobile width, columns, narrow column]
---

# Test the widget in narrow boxes every time

- A calendar and its third column once broke out of the border in a narrow column and split a time in two; no automated test looked at it.
- So one command tests the widget on several themes at four widths: two thirds of the page, 300 px, 280 px and a phone. It is mandatory before every upload, together with the plugin check.
- When a screenshot shows only a placeholder button, the test licence is not active: the script says what to do.

Why: the owner said that now that we know it, it must be checked every time.
