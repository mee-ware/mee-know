---
name: mee-know
description: Retrieve project knowledge from the local mee-know markdown base via the CLI. Use when a question depends on project decisions, rules, past bugs, conventions, the current status, or any fact that might be written in the notes; also when checking note health, OKF catalog, backlinks or related notes.
argument-hint: "[the question or task]"
---

# mee-know

The notes are plain markdown files in `MEE_KNOW_DIR` (default `./memory`).
There is no MCP server and no tool to call: mee-know is deliberately CLI-first
because tool definitions cost tokens on every message. Run the CLI from the
terminal instead.

## Before answering a question about this project

```bash
mee-know context -- "<the user's question>"
```

It prints a bounded block: rules, areas, note map, recent `STATUS.md` sections
and the matching lines with path and line number. Cite `path:line` and the date
when you use a fact. If the fact is not in the block, say you don't know: never
invent an answer from a note you did not see.

The `--` is required: a question starting with `-` must not become a flag.
`--json` gives `{decision, area, block, results}`; `--explain` prints decision
and counters as JSON on stderr. The command always exits 0 and never blocks.

## Other commands

| Need | Command |
| --- | --- |
| ranked lines only, up to 20 | `mee-know search "<words>"` |
| note health (links, frontmatter, OKF warnings, backlinks) | `mee-know lint [--json]` |
| OKF v0.2 catalog and event log | `mee-know okf [--write]` |
| related notes (cached vectors or word overlap) | `mee-know related <note>` |
| refresh the marked briefing in AGENTS.md / CLAUDE.md | `mee-know briefing --write --file AGENTS.md` |
| session summary | `mee-know status` |

## Rules

- Do not add an MCP server or a language-model tool for this. Do not call a
  model to search: BM25 + optional local embeddings are already the search.
- Do not edit notes to make a search pass; the `--explain` output explains the
  ranking, and `lint` reports what is wrong with the notes.
- `MEE_KNOW_MAX_BYTES` (default 7500) caps the block; `MEE_KNOW_BACKEND=grep`
  forces words only when the embedding endpoint is unavailable.
- Configuration lives in the environment or `~/.config/mee-know/env`. All
  variables are in the repository README.
