---
title: Run long tests through the one-shot launcher
description: Long tests run as a single service job with the full path and report their outcome in a log line; no foreground, no background ampersand.
aliases: [long test, launchd, background job, test log, launcher]
---

# Run long tests through the one-shot launcher

- Long tests on the machine go through the one-shot launcher with a label, a folder, a log and the command to run.
- It is launched as a user service (launchd) with the full path, including the folder of the command-line tool needed.
- One single run, no duplicates; the outcome is the result line in the log file.
- Do not use the foreground, the background ampersand or nohup: they die with the command.
