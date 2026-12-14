# How to write a note

A note is markdown with a short frontmatter:

```markdown
---
title: Short name
description: One line that says when this note applies.
aliases: [word, another word]
---

# The rule

What the agent must do, and why.
```

Rules:

- One decision per file. A file that says three things is three notes.
- Rule first, then the reason: the reason is what lets you apply it to a new case.
- `description` stays on one line: it is what shows in the entry-door map.
- `aliases`: the words you or the agent would use for the thing, so grep finds it.
- Keep notes short: past 40 lines it is a document, not a note.
- Fake data only. Never real names, emails, keys or addresses (see
  `../memory/rules/no-real-data.md`).
