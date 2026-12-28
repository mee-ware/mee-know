# mee-know

<img src="docs/mee-know-icon.png" width="96" alt="mee-know icon">

**Proactive: your notes reach the model before it answers, on every message, on every agent.**

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-blue.svg)]
[![Network: none](https://img.shields.io/badge/network-none-orange.svg)]
[![Install: one command](https://img.shields.io/badge/install-one%20command-purple.svg)]

mee-know is proactive: it keeps your notes as plain markdown files on disk and,
before the model answers, injects a short block into its context. The rules,
the areas, a map of the notes, the current status, and the pieces of memory
that match the question. If the area, the folder and the question haven't
changed, it reuses the same block and doesn't search again.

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
OpenCode, DeepSeek Harness and Freehand through thin hooks. It runs in production
on the whole OpenMausBot fleet of bots.

```
local markdown notes
        |
        v
search            (BM25 words, fused with local embeddings when the endpoint answers)
        |
        v
hooks inside Claude Code, Codex, OpenCode, DeepSeek Harness, Freehand
        |
        v
short block injected into context before the model responds
```

<img src="assets/mee-know-icon.png" width="96" alt="mee-know">

The core is deliberately lean: Python 3.10+ standard library only for the CLI.
Word search is BM25. When a local OpenAI-compatible embedding endpoint answers
(Qwen3-Embedding 0.6B on MTPLX, Ollama or LM Studio), mee-know saves the note
vectors next to its state and fuses the meaning ranking with the words; when the
endpoint is off, it uses words only. The notes never change either way.

## The problem: tokens and time

Adding a rule to `CLAUDE.md` or `AGENTS.md` is not memory: it is a suggestion
the model can read, acknowledge, and ignore. You pay for it in tokens, you argue
with the model, the clock runs, and the same mistake comes back next week.

The real problem is different: the warehouse is full, but the model never looks inside
it. It reinvents the wheel, burns tokens, and the next model starts from zero
again. mee-know was built to put the warehouse in front of the model at the
moment it decides — once, the same for every model. It is not a tool the
model calls: it is a hook that acts before the model decides to search.

Measured on this warehouse (185 notes, 19/12/2026): the whole base is about
124,000 tokens; one question gets a block of about 746 tokens, 0.6% of it,
in about 0.11 seconds. Fifty messages a day: the whole note map would cost
about 430,000 tokens, the block about 80,000. Run `scripts/misura.py` to
measure yours.

Token math at DeepSeek API list prices (15/12/2026, 50 messages a day): the
whole note map sends 6,402 more tokens per message than the block, about
9.6 million tokens a month. At deepseek-flash peak ($0.30 per million input)
that is about $2.90 a month per developer; at deepseek-v4-pro ($1.32) about
$12.70; off-peak is half. Prompt caching lowers both rows. The bigger saving
does not show in the token bill: the model stops re-reading your whole map and
stops rewriting what you already decided.

Accuracy on 185 notes and 112 paraphrased Italian questions (19/12/2026), right
note in top-1 / top-6 / top-40: **word search (BM25) 31 / 55 / 83**; **words plus
local Qwen3-Embedding 0.6B, fused with the word score, 58 / 87 / 104**. On 8
questions worded like the notes, word search gets 8/8. Engram on the same notes
did 30 / 52 / 84 (words) and 37 / 62 / 89 (bge-small).

Run `scripts/misura-precisione.py` with your own
`prove.tsv` to measure yours.

## Benchmark

Latest run (19/12/2026): 185 notes and 112 paraphrased Italian questions,
counting where the expected note lands (top-1 / top-6 / top-40):

| setup | top-1 | top-6 | top-40 | ms/question |
| --- | --- | --- | --- | --- |
| words only (BM25) | 31 | 55 | 83 | 19 |
| words + local Qwen3-Embedding 0.6B | 58 | 87 | 104 | 114 |

On 8 questions worded like the notes, word search gets 8/8. The block averages
746 tokens per question, down from 2,687 at the start. Run
`scripts/misura-precisione.py` with your own `prove.tsv` to measure yours.


## Teamwork with no subscription

One git repository is the team's knowledge base: complete and independent. No
hosted database, no per-seat plan. Clone the folder, point
mee-know at it, and every person and every agent reads the same notes. Git
gives history, review and merges for free; mee-know gives the search and the
injection. Nothing leaves your machines, and the only cost is the model you
already use.

## Architecture & Local Performance

mee-know runs locally on macOS, Windows and Linux with zero cloud lock-in.

- **Fast local search:** BM25 word search with a saved index, fused with local Qwen3 embeddings when the endpoint answers.
- **Local Context:** all files stay on your system.
- **Optional Embeddings:** supports local Qwen3 embeddings via MLX (MTPLX runtime on Apple Silicon) or any OpenAI-compatible endpoint, without
  external API calls.

### Model Prerequisites - Optional for semantic search

Semantic search needs a local OpenAI-compatible embedding endpoint: set
`MEE_KNOW_EMBED_URL` (default `http://127.0.0.1:8000/v1/embeddings`),
`MEE_KNOW_EMBED_MODEL` (Qwen3-Embedding 0.6B in our setup) and
`MEE_KNOW_EMBED_KEY`. Vectors of the notes are saved in `note-vectors.npz` and
rebuilt only when a note changes. The default word search works without any
endpoint, and the hooks never fail when the model is missing.

## Quickstart

```bash
git clone https://github.com/mee-ware/mee-know.git && cd mee-know
./installa.sh --dry-run     # see what it would touch
./installa.sh --prova       # install and self-test on the example notes
```

The installer links the command into `~/bin` (or `~/.local/bin`) and, where it
finds their folders, the hooks of Claude Code, Codex, OpenCode, DSH and Freehand. It never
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
bash scripts/install.sh     # copies the hooks, with backups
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
     +-- results      BM25 word search, fused with local Qwen3 embeddings when available, up to 6 files with path and line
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
2. **Search is BM25 plus local meaning.** A saved word index scores the
   questions in words (BM25); when the local Qwen3-Embedding 0.6B endpoint
   answers, its ranking is fused with the word score. When the endpoint is off
   it uses words only. No network, and you can see what it found.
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
| `MEE_KNOW_MAX_BYTES` | `12000` | Byte cap of the block `context` prints: over the cap it is cut at a line boundary and says so. `0` removes the cap. |
| `MEE_KNOW_SOURCE_ROOT` | (empty) | Folder of the files notes describe: relative `source:` paths are resolved from here. |
| `MEE_KNOW_BACKEND` | `auto` | How search works: `auto` fuses BM25 words with the local embedding ranking when the endpoint answers, otherwise uses words only; `grep` forces words; `semantic` forces the meaning ranking. |
| `MEE_KNOW_EMBED_URL` | `http://127.0.0.1:8000/v1/embeddings` | OpenAI-compatible endpoint of the local embedding model. |
| `MEE_KNOW_EMBED_MODEL` | `text-embedding-qwen3-embedding-0.6b` | Model name sent to the endpoint. |
| `MEE_KNOW_EMBED_KEY` | `mtplx` | Bearer key of the endpoint. |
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
| `mee-know review` | Optional human review: lists notes changed since your last confirmation, with date and title. `--ok` confirms them all. Nothing is injected and nothing blocks. |
| `mee-know lint [--json]` | Checks the notes: broken `[[links]]`, missing name/title or description, duplicate names, orphan notes and stale sources. Exits 1 on broken links, missing frontmatter or stale sources. |
| `mee-know link NOTE SOURCE` | Records in the note's frontmatter the file it describes (`source`) and its sha256 (`source_hash`). When that file changes, the note is stale and stays out of search. |
| `mee-know conflicts [FILE ...] [--recent] [--all]` | Lists notes similar to the given note (or to notes changed since the last check), so a contradiction is seen before it is forgotten. Read-only; it never writes or blocks. The Claude Code hook `controlla-simili.py` runs it after Write/Edit on a note. |
| `mee-know log [message ...]` | Appends a dated line to `.mee-log/log.md`; with no message it shows the last lines. The folder starts with a dot, so the log is never a note. |
| `mee-know ingest FILE` | Optional and off by default: asks a local chat model to turn one source file into notes. Needs `MEE_KNOW_CHAT_URL` and `MEE_KNOW_CHAT_MODEL`; no cloud, no key required. |

## Always-on notes (trigger)

A note can ask to be injected whole whenever a word shows up. Put a regex in
the frontmatter:

```
trigger: deepseek|openrouter|max_tokens
```

When the question matches, the note's text goes into the block before the
results, no search needed. It is for the rules you never want missed: a token
limit, a safety rule, a "do not touch this" warning. No match, no cost.

## Notes that follow their source

A note can be tied to the file it describes:

```
mee-know link memory/rules/discount.md src/lib/slots.ts
```

This writes `source:` and `source_hash:` (the sha256 of the file) in the note's
frontmatter. On every search the hash is checked: when the file changed or
disappeared the note is stale, stays out of the block and its map, and
`mee-know lint` lists it. Run `mee-know link` again after reading the note and
rewriting it. Notes without `source_hash` are never checked. (Idea from Flint,
see CREDITS.md.)

## Byte cap of the injected block

`context` prints at most `MEE_KNOW_MAX_BYTES` UTF-8 bytes (12000 by default):
when the door, the trigger notes and the results go over, the block is cut at a
line boundary and its last line says the cap was reached. The full block is
still saved in `last-block.json`; only what is injected is cut. `0` removes
the cap.

## Optional: human review

Rules change daily. `mee-know review` shows the notes written since the last time you looked (path, date, title); `mee-know review --ok` marks them as seen. It is optional: nothing is injected, nothing blocks, and the hooks never wait for a human.

### Contradictions: similar notes at save time

Superseding is explicit: the new note is written first, the old one gets `status: superseded` in the same change with a date and a pointer, and search skips it. To catch an implicit contradiction earlier, `mee-know conflicts <file>` lists the notes that talk about the same things as the note just written, with the words they share; `mee-know conflicts` checks the notes changed since the last check and `mee-know conflicts --all` checks every note. It only flags candidates: the model or the person reads them and, if one contradicts, marks the old note superseded. With the `controlla-simili.py` hook in Claude Code the check runs by itself after Write or Edit on a note.

## Keeping the notes healthy: lint and log

`mee-know lint` reports broken `[[links]]`, notes without name/title or description, duplicate names and orphan notes. Orphans are warnings (many notes are old and never linked); broken links and missing frontmatter make it exit 1, so it can run in a check. `mee-know log "ingest article"` appends a dated line to `.mee-log/log.md`, which stays out of the note map.

### Optional: ingest with a local model

`mee-know ingest fonte.md` reads one source file, asks an OpenAI-compatible chat endpoint to write 2-3 markdown notes with frontmatter, writes the new files and appends a log line. It is off unless `MEE_KNOW_CHAT_URL` and `MEE_KNOW_CHAT_MODEL` are set; for a local reasoning model set `MEE_KNOW_CHAT_NO_THINK=1`. The generated notes still need a look and `mee-know lint`. No cloud service and no API key are required: a local model is enough.

## Hooks

Thin adapters, one job: run `mee-know context "<prompt>"` before the model
answers and put the block in front of it. They cover Claude Code, Codex,
OpenCode, DeepSeek Harness and Freehand. They only ever *add* context; none of
them can block a tool call. Each is silent on failure (missing CLI, non-zero
exit, empty output, timeout): the turn goes on exactly as it was without the
block. Install them with `installa.sh` or `scripts/install.sh`; details in
[hooks/README.md](hooks/README.md).

**Freehand** runs prompt hooks too. Its message hook
(`~/.freehand/hooks/user-prompt.py`) and its prompt builder call
`~/bin/kb-context`, which runs `mee-know context "$@"`; Freehand also runs the
Claude Code hooks bridge (`~/.freehand/hooks/freehand-claude.py`). Point
`~/bin/kb-context` at the CLI and the same block is injected before the model
answers. No `AGENTS.md` instruction is needed any more.

    # ~/bin/kb-context
    exec python3 /path/to/mee-know/bin/mee-know context "$@"

## The full system: local embeddings

When the warehouse grows (thousands of notes, sessions, code), an index goes
behind the notes, without touching them:

- **Note vectors** (`note-vectors.npz`): saved next to the state, rebuilt only
  when a note changes; no search service in between.
- **Qwen3-Embedding-0.6B** (Apache-2.0): the embedding model we picked, 1024
  dimensions, a little over 1 GB, served locally by an OpenAI-compatible
  endpoint (MTPLX on Apple Silicon, Ollama, LM Studio, or a cloud service). It
  is the pick of the moment, not a requirement: any other embedding model that
  endpoint serves (a bigger Qwen, BGE, E5, a hosted one) can take its place
  without touching mee-know or your notes.
- **Supabase/Postgres** (free tier, 500 MB): the hosted alternative, with
  pgvector and hybrid BM25 + vector search.

The rule: notes stay markdown, the index is replaceable, the LLM is optional.
The brain is the warehouse, not the engine that searches it. The full walkthrough
— how to serve the embeddings locally, how to measure
before you trust it — is in [docs/TUTORIAL.md](docs/TUTORIAL.md).

## Honest limits

- **The word search alone can miss paraphrases.** BM25 cuts the question into
  words: a question with the wrong words does not find the right note (31/112
  top-1). That is why notes have `aliases` and why the local Qwen3-Embedding
  0.6B ranking is fused with the words (58/112 top-1).
- **Embeddings are local and optional at runtime.** Vectors are saved in
  `note-vectors.npz` and rebuilt only when a note changes. When the
  OpenAI-compatible endpoint is off, mee-know falls back to words only.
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
- **Implicit contradictions are flagged, not judged.** `mee-know conflicts` points at the notes that overlap with a new note using the words and the local embeddings; it does not read them with a model. Deciding whether the old note is now wrong, and marking it superseded, is still the job of the person or the agent.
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
the local Qwen embeddings, how to measure — is in
[docs/TUTORIAL.md](docs/TUTORIAL.md).

## Credits

v1.0 uses no third-party libraries: Python standard library only. The entry-door, status-log and date-rule ideas come from the <a href="https://github.com/kvsdileep/company-brain-starter-kit">Company Brain Starter Kit by Dileep</a> (MIT); the architecture idea from OKF (Open Knowledge Format, Google Cloud). Claude (Claude Code) built the first version of mee-know; most later work was with DeepSeek, with Codex and Gemini in smaller parts. <a href="https://github.com/rohitg00/agentmemory">Agent Memory</a> (Apache-2.0) was the external search service we used until 18/12/2026, and we no longer do. The wiki-maintenance loop (ingest, query, lint, index, log) is inspired by Andrej Karpathy's "LLM Wiki" (https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). The embedding model is Qwen3-Embedding-0.6B (Apache-2.0) served through a local OpenAI-compatible endpoint. Ideas from the Karpathy LLM Wiki thread: Alireza Abbasi (RDASE, Desk) and RealMonoid (sources and contradictions). With thanks to JustVugg for [Flint](https://github.com/JustVugg/flint) (Apache-2.0): notes that follow their source, and the byte cap of the injected block, come from its ideas (v1.8). Full list in [CREDITS.md](CREDITS.md).

## How it was built

The first version was written with Claude (Claude Code). Most of the later work
was with DeepSeek; Codex had a smaller part, and Gemini too. The code is plain
Python and checks itself with `bash scripts/check.sh`.

## License

MIT for the mee-know code. Third-party parts keep their own license.

## Contributors

- Claude Code (Anthropic)
- DeepSeek
- OpenMausBot
- Codex (OpenAI)
- Freehand
- LM Arena (independent review and fixes, December 2026)
