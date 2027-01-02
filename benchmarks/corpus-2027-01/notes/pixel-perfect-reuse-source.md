---
title: Pixel-perfect means reusing the source
description: To bring a page to pixel-perfect, reuse the original HTML and CSS and the scripts already written; do not rewrite the layout by eye.
aliases: [pixel perfect, visual comparison, screenshot diff, reuse CSS, layout copy]
---

# Pixel-perfect means reusing the source

- Method that worked: a self-contained section, the original CSS copied word for word, prefixed class names, local lazy images, no external JavaScript. The layout is not rewritten by eye: the source is reused, so the result matches by construction.
- Before building anything, look at home: notes, repositories, downloads, projects and scripts already written. Then reuse.
- For comparisons, tools already exist: controlled-browser captures with equal margins and forced lazy images; screenshot of both pages with a pixel difference count and the worst bands; numeric measurement with a browser automation tool.
- Freeze the widget in a fixed state before measuring the last difference.

Why: the closer the page stayed to the original CSS and markup, the smaller the difference became.
