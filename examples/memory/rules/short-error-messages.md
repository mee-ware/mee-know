---
title: Short error messages
description: Error messages stay short and never leak internals.
aliases: [error message, errors, wording]
---

# Short error messages

- Never write the internal error code on its own: if needed, it goes at the
  end, in smaller text.
- One sentence, then the action: "The date is full. Pick another one."
- A message that says the wrong thing is a defect, not a style choice.
