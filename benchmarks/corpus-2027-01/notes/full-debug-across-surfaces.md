---
title: A full debug covers every surface
description: Every feature is checked on every surface it appears on (widget, panel, staff phone, dashboard, email, API) and must behave the same.
aliases: [every surface, consistency, full debug, dashboard, staff view]
---

# A full debug covers every surface

- A "full debug" means every function of the plugin on every surface where it appears: widget, admin panel, staff phone view, dashboard, email, API.
- Make a table of features by surfaces; verify each crossing: present, equal, translated, before saying done.
- The same function showing in one surface and missing in another is a defect.
- Never deliver with known defects.

Why: the staff dashboard on the phone did not show fixed menus while the waiter panel did: same function, two surfaces, two behaviours.
