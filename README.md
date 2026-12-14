# mee-know

**Your notes reach the model before it answers — on every message, on every agent.**

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-blue.svg)]
[![Network: none](https://img.shields.io/badge/network-none-orange.svg)]
[![Install: one command](https://img.shields.io/badge/install-one%20command-purple.svg)]

mee-know keeps your notes as plain markdown files on disk and, before the model
answers, injects a short block into its context: the rules, the areas, a map of
the notes, the current status, and the pieces of memory that match the
question. If the area, the folder and the question haven't changed, it reuses
the same block and doesn't search again.

```bash
git clone https://github.com/mee-ware/mee-know.git && cd mee-know
./installa.sh --prova     # one command: install + self-test
```

This is what the model sees before it answers (fake example, shortened):

```
# mee-know — entry door
Rules: don't invent; cite the file and date; no customer data.
Areas: booking, design, rules
Map:
- no-availability.md · Booking widget with no availability — How the widget behaves when there is no space on that date.
Area: booking. Searched: 14/12 08:30.

--- RESULTS (up to 6 files, with path and line) ---
booking/no-availability.md:9: When the chosen date has no space, the widget must not show an empty grid.
```

One knowledge base, every agent: the same block goes to Claude Code, Codex,
OpenCode and DeepSeek Harness through four thin hooks. It runs in production
on the whole OpenMausBot fleet of bots.

```
local markdown notes
        |
        v
search            (keyword grep in v1.0, local embeddings in 1.1)
        |
        v
hooks inside Claude Code, Codex, OpenCode, DeepSeek Harness
        |
        v
short block injected into context before the model responds
```

<img src="assets/mee-know-icon.png" width="96" alt="mee-know">

v1.0 is deliberately lean: Python 3.10+ standard library only for the CLI,
grep for search. The full system — local embeddings with Qwen and a semantic
Agent Memory index — is documented in [docs/TUTORIAL.md](docs/TUTORIAL.md) and
lands as an optional backend in 1.1 (`MEE_KNOW_BACKEND=agentmemory`); the
notes never change.

## The problem

Adding a rule to `CLAUDE.md` or `AGENTS.md` is not memory: it is a suggestion
the model can read, nod at, and ignore. You pay for it in tokens, you argue
with the model, and the same mistake comes back next week.

The real problem is different: the warehouse is full, but the model never opens
it. It rewrites the wheel, burns tokens, and the next model starts from zero
again. mee-know was built to put the warehouse in front of the model at the
moment it decides — once, the same for every model.

## What it is (and isn't)

It is a RAG in the strict sense: it retrieves notes and puts them in context
before the model answers. It is not a database, not a model, not a note-taking
app. The architecture is the **OKF + RAG** mix: markdown notes are the
authoritative part (Open Knowledge Format: approved facts live in versioned
markdown files), retrieval is the RAG part. v1.0 does the lexical part; the
semantic index is optional and comes later.

- **Retrieval:** grep over the notes (words, not concepts), plus the entry door
  and the status. No vectors in v1.0; the semantic index is the next step.
- **Augmentation:** the block enters the model's context; the model generates.
- **Just in time:** the block is built at question time, not preloaded.
- **Git:** notes are versioned markdown files; the history is in the repo.

## Quickstart

```bash
git clone https://github.com/mee-ware/mee-know.git && cd mee-know
./installa.sh --dry-run     # see what it would touch
./installa.sh --prova       # install and self-test on the example notes
```

The installer links the command into `~/bin` (or `~/.local/bin`) and, where it
finds their folders, the hooks of Claude Code, Codex, OpenCode and DSH. It never
overwrites anything without a `.bak`, never deletes anything, and every hook is
optional. Then point it at your notes:

```bash
export MEE_KNOW_DIR="$HOME/my-project/memory"
export MEE_KNOW_STATUS="$HOME/my-project/STATUS.md"
mee-know context "how does the widget behave when there is no space?"
```

Manual install, if you prefer:

```bash
git clone https://github.com/mee-ware/mee-know.git
cd mee-know
chmod +x bin/mee-know
export PATH="$PWD/bin:$PATH"
bash scripts/install.sh     # copies the four hooks, with backups
bash scripts/check.sh       # audit + test suite
```

Hook details and the exact JSON to register for Claude Code and Codex are in
[hooks/README.md](hooks/README.md).

## How it works

```
user question
     |
     v
hook (Claude Code / Codex / OpenCode / DSH)
     |
     v
mee-know context "<question>"
     |
     +-- entry door   rules, areas, map of the notes (max 20), chosen area
     +-- status       first 2 sections of STATUS.md
     +-- results      grep over the notes, up to 6 files, with path and line
     |
     v
model context
```

Example output (fake data, from `examples/`, shortened):

```
# mee-know — entry door
Rules: don't invent; if the fact isn't here, say so; cite the file and date; no customer data.
Areas: booking, design, rules
Map:
- no-availability.md · Booking widget with no availability — How the widget behaves when there is no space on that date.
- closed-dates-by-hand.md · Dates closed by hand — A manually closed date is a choice, not leftover data.
Area: booking. Searched: 14/12 08:30.

--- STATUS (first 2 sections of MEE_KNOW_STATUS) ---

## 2026-12-10 - Booking widget: "fully booked" case closed

Done: when the date has no space, the widget shows the chosen data and the
first free date, instead of an empty grid.

--- RESULTS (up to 6 files, with path and line) ---

booking/no-availability.md:9: When the chosen date has no space, the widget must not show an empty grid.
booking/closed-dates-by-hand.md:7: - A date closed by hand is a choice: skip it, without treating it as an error.
rules/short-error-messages.md:9: - Never write the internal error code on its own: if needed, it goes at the end.
```

The area is the one named in the question ("booking: ..."). If you name none,
it is the area with the most results; if there are none, the last one used; if
there has never been one, the first area alphabetically, or `general` when the
notes are not in subfolders.

Four things to know:

1. **The entry door is generated, not a file.** The engine reads the notes'
   frontmatter (`title`, `description`, `aliases`) and builds the map. Nothing
   to maintain by hand.
2. **Search is grep.** Words, not concepts. No LLM, no vectors, no network:
   same input, same output, and you can see what it found.
3. **Reuse.** `context` saves `{area, mtime, block, terms}` in
   `MEE_KNOW_STATE/last-block.json`. On the next question it reuses the block
   when the area, the folder's modification time and the question's words are
   close enough; when the question changes, it searches again. When it reuses,
   it says so on stderr. If you touch a note the mtime changes and the search
   runs again, and the same happens when the saved block is older than
   `MEE_KNOW_MAX_AGE_DAYS` days.
4. **The gate is optional.** With `mee-know gate` a hook can block edits until
   the agent has searched. The default does not block: the entry door in
   context is enough. `context` runs the search and marks the session as
   searched; it always exits 0, even on an empty folder.

## Configuration

Everything is environment variables. The only one you must set is
`MEE_KNOW_DIR` (or have a `memory/` folder in the project, which is the
default).

| Variable | Default | What it does |
| --- | --- | --- |
| `MEE_KNOW_DIR` | `./memory` | The folder of markdown notes. |
| `MEE_KNOW_STATUS` | `./STATUS.md` | The status file. If missing, the STATUS block is skipped. |
| `MEE_KNOW_STATE` | `~/.local/state/mee-know` | Where `last-block.json` (reuse) and the gate state live. |
| `MEE_KNOW_AREAS` | subfolders of `MEE_KNOW_DIR` that hold notes | The areas, comma-separated. |
| `MEE_KNOW_MAX_AGE_DAYS` | `7` | A saved block older than N days is discarded and the search runs again. |
| `MEE_KNOW_BACKEND` | `grep` | How search works. In this version only `grep`. |
| `MEE_KNOW_BIN` | `mee-know` | Path of the CLI, used by the hooks. |

## Commands

| Command | What it does |
| --- | --- |
| `mee-know context "<question>"` | Prints door + status + results. Never blocks, always exits 0. With `--json` prints `{decision, area, block, results}`. |
| `mee-know search "<query>"` | Search only: up to 20 lines from the matching files, with path and line. |
| `mee-know gate [--session S]` | Exits 2 if this session has not searched yet. Optional. |
| `mee-know prompt` | Marks the session as "to search" (the hook calls it on every message). |
| `mee-know mark` | Marks the session as "searched". |
| `mee-know status` | Summary: notes folder, note count, areas, status file, state folder, session gate, last saved block. |

## Hooks

Four thin adapters, one job: run `mee-know context "<prompt>"` before the model
answers and put the block in front of it. They only ever *add* context; none of
them can block a tool call. Each is silent on failure (missing CLI, non-zero
exit, empty output, timeout): the turn goes on exactly as it was without the
block. Install them with `installa.sh` or `scripts/install.sh`; details in
[hooks/README.md](hooks/README.md).

## Where the ideas came from

mee-know was not born from the starter kit, and the order matters. The notes,
the entry door and the hooks were already running here before Dileep's Company
Brain Starter Kit entered the picture. This repository is that working setup,
tidied up and published on 13/12/2026.

From the kit (MIT, github.com/kvsdileep/company-brain-starter-kit) came four
ideas and no code:

- the entry door: a short text generated from the notes, placed in front of the
  question;
- a status log, so the agent knows where the work stands today;
- the rule "source and date" on every answer;
- "rewrite, do not append": a note stays a decision instead of a pile of rows.

The mechanism is where the two differ. The kit is a document stack a person
reads. mee-know hooks the base into four harnesses and puts a short block in
front of the model before it answers.

## The full system: embeddings and Agent Memory

When the warehouse grows (thousands of notes, sessions, code), an index goes
behind the notes, without touching them:

- **Agent Memory** (Apache-2.0): a local memory service with semantic search on
  `localhost:3111`.
- **Qwen3-Embedding-0.6B** (Apache-2.0): the embedding model, 1024 dimensions,
  a little over 1 GB, served locally by an OpenAI-compatible endpoint (MTPLX on
  Apple Silicon, Ollama, LM Studio, or a cloud service).
- **Supabase/Postgres** (free tier, 500 MB): the hosted alternative, with
  pgvector and hybrid BM25 + vector search.

The rule: notes stay markdown, the index is replaceable, the LLM is optional.
The brain is the warehouse, not the engine that searches it. The full walkthrough
— how to serve the embeddings locally, how to run Agent Memory, how to measure
before you trust it — is in [docs/TUTORIAL.md](docs/TUTORIAL.md).

## Honest limits

- **No LLM.** mee-know does not understand the question: it cuts words and
  searches for them. A question with the wrong words does not find the right
  note. That is why notes have `aliases`.
- **No vectors in this version.** No semantic search, no index to build. A
  choice: grep never hallucinates and never calls anyone. When the warehouse
  grows, the next step is an index behind it (Agent Memory with local Qwen, or
  a free Postgres) without touching the notes.
- **Reuse is keyed on area + folder mtime + question similarity.** A question
  very close to the previous one can get the previous results; touch a note or
  change the words and it searches again.
- **No network.** It calls no services, sends no telemetry, nothing leaves
  anywhere.
- **The gate is a courtesy, not a security.** An agent that does not use the
  hook ignores the gate. It reminds, it does not prevent. And `context` does not
  open the gate by itself: `search` or `mark` does.
- **It does not remove bugs.** It removes blind edits and repeated searches.
  Tests are still necessary.
- **The memory belongs to whoever writes it.** A badly written note is noise in
  every answer. Better a few short notes than an archive.
- **Requirements:** the CLI needs Python 3.10+ and nothing else; the OpenCode
  and DSH hooks are JavaScript and run in the agent's own Node runtime.

## Security

Notes enter the model's context, so they end up in session logs and often in the
repository: no keys, no private machine paths, no real customer data — only
fake examples. Run `bash scripts/check.sh` before publishing a fork or a memory
folder. Full policy in [SECURITY.md](SECURITY.md).

## Tutorial

The complete guide — why it exists, the OKF + RAG architecture, install, hooks,
the full system with Qwen embeddings and Agent Memory, how to measure — is in
[docs/TUTORIAL.md](docs/TUTORIAL.md).

## Credits

v1.0 uses no third-party libraries: Python standard library only. The entry-door
and status-log idea comes from the Company Brain Starter Kit by Dileep (MIT);
the architecture idea from OKF (Open Knowledge Format, Google Cloud). The
semantic backend of the full system is Agent Memory (Apache-2.0) with
Qwen3-Embedding-0.6B (Apache-2.0). Full list in [CREDITS.md](CREDITS.md).

## License

MIT for the mee-know code. Third-party parts keep their own license.
