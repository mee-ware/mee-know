---
title: An idea dictated by voice becomes a note
description: When the owner dictates an idea aloud from the phone, the bot turns it into a knowledge base note, rewritten whole and not appended.
aliases: [voice idea, dictation, new note, knowledge base, rewrite]
---

# An idea dictated by voice becomes a note

- A voice message arrives at the bot as text (the app transcribes it). From there the bot works without asking:
  1. Decide whether the idea is new or concerns an existing note.
  2. If new: create a note with a short name, a one-line description using the words one will search it by, and its metadata.
  3. If the note exists: rewrite it whole with the idea inside, do not add lines at the end. History stays in the revision history, not in the tail of the file.
  4. If the idea contradicts an old note, the last one said wins: correct the note and write in the body that it was changed by the owner on that date.
  5. Reply in one line: the note name and what was changed.
- Do not invent details the owner did not say.
- Do not touch customer data (texts, prices, photos) without an explicit order.
- Do not make a note out of every sentence: if it is not a rule, a decision or a verified fact, it is not a note.

Why: the value of the base is that the next day the bot finds the idea by itself, injected before the answer; an idea said aloud and never written is lost.
