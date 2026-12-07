# Writing memory files

A memory file is plain markdown with a small frontmatter block:

```markdown
---
title: Short name
description: One line that explains when this note matters.
aliases: [word, other word]
---

# The rule

What should the agent do, and why.
```

Guidelines:

- One decision per file. A file that says three things is three memories.
- Write the rule as an instruction, not as a story.
- Put the reason after the rule; the reason is what lets an agent apply it to a
  new case.
- Keep examples fake. Never put customer names, emails, tokens or private URLs
  in a memory file.
