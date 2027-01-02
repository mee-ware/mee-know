---
title: One-sided blank space with full width and auto margins: suspect box-sizing
description: With width 100 percent, a max-width and auto margins, more blank on one side usually means the element's own box-sizing, not centring.
aliases: [box-sizing, lopsided margin, centered box, padding overflow, negative margin]
---

# One-sided blank space with full width and auto margins: suspect box-sizing

- When an element with full width, a max-width and auto margins shows more blank on one side, first check its computed left and right margins. If they differ and one is negative, suspect the box-sizing of the element itself, not its parents and not its children.
- Cause seen: a rule making every child border-box did not include the element, which stayed content-box; its own padding added to the full width, the real box overflowed the parent, and the browser put the whole excess on one margin.
- Add border-box to the element that has the padding and it is fixed, without touching margins or containers.
- Do not assume it is the same bug seen before: same family of symptom, not the same cause. Measure from zero before copying a fix.

Why: three rounds were lost moving containers when the cause was one CSS property on the one wrong element.
