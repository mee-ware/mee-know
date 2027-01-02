---
title: Overlays are attached to the body
description: A theme section with overflow hidden and a transform clips even a position fixed; every new window or overlay is appended to the body before showing it.
aliases: [overlay, position fixed, transformed ancestor, clipped, modal, popup]
---

# Overlays are attached to the body

- A theme section with overflow hidden and a transform clips even a fixed-position element printed inside the content.
- So every new window or overlay of the plugin is appended to the page body before it is shown.
- Each one gets a browser test that opens it at desktop and phone widths; the test must be green on the new code and red on the previous commit.
- Narrow-box tests open only the widget; PHP tests do not draw: overlays need their own check.

Why: a staff access box printed inside the content came out cut on a real site; the owner asked for it to be added so the next time it gets verified.
