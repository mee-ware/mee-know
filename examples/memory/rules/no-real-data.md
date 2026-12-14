---
title: No real data in examples
description: Examples and notes only ever use fake data.
aliases: [privacy, fake data, secrets, test data]
---

# No real data in examples

- No keys, tokens or passwords in notes or examples, not even expired ones.
- No real customer names, emails, addresses or phone numbers.
- No private paths of anyone's machine (/Users/..., /home/...).
- If a rule needs a real value, write the rule without the value: the value
  lives in the system, not in the note.

Run `bash scripts/check.sh` before publishing a fork or a memory folder.
