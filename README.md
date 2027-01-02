# mee-know

<img src="docs/mee-know-icon.png" width="96" alt="mee-know icon">

**Proactive: your notes reach the model before it answers, on every message, on every agent.**

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-blue.svg)]()
[![Python: 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)]()
[![Install: one command](https://img.shields.io/badge/install-one%20command-purple.svg)]()

mee-know keeps your notes as plain markdown files on disk and, before the model
answers, injects a short block into its context: the rules, the areas, a map of
the notes, the current status, and the pieces of memory that match the question.
If the area, the notes and the question have not changed, it reuses the same
block and does not search again.

```bash
git clone https://github.com/mee-ware/mee-know.git && cd mee-know
./installa.sh --dry-run     # see what it would touch
./installa.sh --prova       # install + self-test on the example notes
```

This is what the model sees before it answers (fake example, shortened):

```
# mee-know — entry door
Rules: don't invent; if the fact isn't here, say so; cite the file and date; no customer data.
Areas: booking, design, rules
Map:
- no-availability.md · Booking widget with no availability — How the widget behaves when there is no space on that date.
Area: booking. Searched: 14/12 08:30.

--- RESULTS (1 file(s), with path and line) ---

booking/no-availability.md:9: When the chosen date has no space, the widget must not show an empty grid.
```

One knowledge base, every agent: the same block goes to Claude Code, Codex,
OpenCode and DeepSeek Harness through thin hooks, and to VS Code through a CLI
extension. It runs in production on the whole OpenMausBot fleet of bots.

```
local markdown notes
        |
        v
search            (BM25, keywords and local chunk embeddings, fused by RRF k=60)
        |
        v
hooks inside Claude Code, Codex, OpenCode, DeepSeek Harness
        |
        v
short block injected into context before the model responds
```

The core is deliberately lean: Python 3.9+ standard library for the CLI, no
runtime dependency at all. Word search is BM25. When a local OpenAI-compatible
embedding endpoint answers (Qwen3-Embedding 0.6B on MTPLX, Ollama or LM Studio),
mee-know saves one vector per overlapping passage of each note in its own SQLite
index and fuses the meaning ranking with the words by **Reciprocal Rank Fusion**
(k=60); when the endpoint is off, it uses words only. Queries carry the Qwen3
`Instruct:`/`Query:` prefix, documents are embedded bare. The notes never
change either way.

## The problem: tokens and time

Adding a rule to `CLAUDE.md` or `AGENTS.md` is not memory: it is a suggestion
the model can read, acknowledge, and ignore. You pay for it in tokens, you argue
with the model, the clock runs, and the same mistake comes back next week.

The real problem is different: the warehouse is full, but the model never looks
inside it. It reinvents the wheel, burns tokens, and the next model starts from
zero again. mee-know puts the warehouse in front of the model at the moment it
decides — once, the same for every model. It is not a tool the model calls: it
is a hook that acts before the model decides to search.

Measured on a 185-note warehouse (19/12/2026, v1.8): the whole base is about
124,000 tokens; one question gets a block of about 746 tokens, 0.6% of it, in
about 0.11 seconds. Fifty messages a day: the whole note map would cost about
430,000 tokens, the block about 80,000. Run `scripts/misura.py` to measure yours.

Token math at DeepSeek API list prices (15/12/2026, 50 messages a day): the
whole note map sends 6,402 more tokens per message than the block, about 9.6
million tokens a month. At deepseek-flash peak ($0.30 per million input) that is
about $2.90 a month per developer; at deepseek-v4-pro ($1.32) about $12.70;
off-peak is half. Prompt caching lowers both rows. The bigger saving does not
show in the token bill: the model stops re-reading your whole map and stops
rewriting what you already decided.

## Benchmark

**Current numbers, measured 2/1/2027 with the code in this repository** (OKF
v0.2, RRF k=60, chunk embeddings) on the anonymised corpus on branch
`benchmark-corpus-2027-01`, folder `benchmarks/corpus-2027-01`: 42 English
notes, 122 paraphrased questions, 20 don't-know traps. Full record, exact
commands and caveats: [benchmarks/RESULTS-2027-01-02.md](benchmarks/RESULTS-2027-01-02.md).

| backend | top-1 | top-6 | top-40 | clean traps | of |
| --- | --- | --- | --- | --- | --- |
| `grep` (BM25 words only) | 85 | 114 | 119 | 0 | 122 answers |
| `auto` (RRF + local dense endpoint) | 85 | 111 | 120 | 0 | 122 answers |
| `semantic` (same fusion, forced) | 85 | 111 | 120 | 0 | 122 answers |

`top-1 / top-6 / top-40` = where the expected note lands; `clean traps` counts
the 20 out-of-scope questions for which the right answer is **no result**.
In the older `misura-precisione.py` format (traps count as unfindable cases,
`of 142`) the same runs are `85 / 114 / 119` (grep) and `85 / 111 / 120`
(auto, semantic).

Three things these numbers say, without spin:

- The dense path **did not improve top-1** here; RRF moves the middle of the
  ranking (top-6 114 → 111, top-40 119 → 120). `auto` and `semantic` are
  identical by design when the endpoint answers: both use `_fuse()`.
- **0/20 clean traps on every backend**: there is no relevance floor, so a
  trap with a shared word gets a weak note back. The entry-door rule ("don't
  invent; if the fact isn't here, say so") is currently the only guard.
- The dense endpoint used for this measurement is a reproducible local
  TF-IDF + TruncatedSVD (LSA) endpoint (`scripts/embedding-lsa.py`, optional
  scikit-learn dev dependency), **not Qwen3**: no Qwen3/Ollama/TEI server was
  available in the measurement sandbox. So the `auto`/`semantic` rows measure
  the RRF + chunking pipeline, not Qwen3-Embedding quality. The Qwen3 prefix
  was disabled for LSA (`MEE_KNOW_EMBED_QUERY_INSTRUCTION=''`). Re-measure with
  a real Qwen3 endpoint before claiming model quality.

On the same corpus, the words-only `context` block averages **3631 bytes**
(≈908 tokens at the rough bytes/4 proxy, cap 7500) and about **67 ms** per call
including interpreter startup.

```bash
# shipped smoke test + CI regression corpus (no model needed)
python3 scripts/misura-precisione.py                       # 7/7 on examples/memory
python3 scripts/eval.py --backend grep --gate               # 24/24 + 24/24 clean traps

# quality corpus (see RESULTS-2027-01-02.md for the full commands)
python3 scripts/eval.py corpus/questions.tsv \
  --dir corpus/notes --status corpus/README.md \
  --backend grep --backend auto --backend semantic
```

The shipped fixtures stay what they are: `tests/fixtures/prove.tsv` is a 7/7
smoke test, and `tests/fixtures/eval/` (24 synthetic notes, 24 paraphrases, 24
traps) is a **CI regression gate** (`tests.test_p0_eval`), not a quality claim
about realistic warehouses. `--gate` is for that corpus; the quality corpus is
a measurement.

**Archived v1.8 measurement** (19/12/2026, private 185-note warehouse, 112
Italian paraphrases, old weighted fusion and truncated embeddings, corpus not
shipped): words `31 / 55 / 83`, words + Qwen3-Embedding 0.6B `58 / 87 / 104`,
Engram `30 / 52 / 84` (words) and `37 / 62 / 89` (bge-small). Kept for
provenance only — those are not numbers of the current code.

## Teamwork with no subscription

One git repository is the team's knowledge base: complete and independent. No
hosted database, no per-seat plan. Clone the folder, point mee-know at it, and
every person and every agent reads the same notes. Git gives history, review and
merges for free; mee-know gives the search and the injection. Nothing leaves
your machines, and the only cost is the model you already use.

## Architecture & local performance

mee-know runs locally on macOS, Windows and Linux with zero cloud lock-in.

- **Fast local search:** BM25 with a SQLite index (`index.db`), fused with local
  Qwen3 embeddings when the endpoint answers.
- **Local context:** notes, status and state all stay on your system.
- **Optional embeddings:** any OpenAI-compatible endpoint (MLX/MTPLX on Apple
  Silicon, Ollama, LM Studio), no external API call.

### Model prerequisites — optional, for semantic search

Set `MEE_KNOW_EMBED_URL` (default `http://127.0.0.1:8000/v1/embeddings`),
`MEE_KNOW_EMBED_MODEL` (Qwen3-Embedding 0.6B in our setup) and
`MEE_KNOW_EMBED_KEY`. Chunk vectors are stored in the `vectors` table of
`index.db` and rebuilt only when a note changes: a long note becomes several
overlapping passages, and its best-scoring chunk represents it. For Qwen3,
queries get `Instruct: <instruction>\nQuery: <question>`; set
`MEE_KNOW_EMBED_QUERY_INSTRUCTION=''` for a model that needs no prefix. The
default word search needs no endpoint, and the hooks never fail when the model
is missing: `MEE_KNOW_EMBED_TIMEOUT_S` (default 3) caps the wait.

## Quickstart

```bash
git clone https://github.com/mee-ware/mee-know.git && cd mee-know
python3 scripts/install.py --dry-run     # print what it would write
python3 scripts/install.py --selftest    # run the CLI on examples/
```

`scripts/install.sh` and `./installa.sh` are thin wrappers around the same
Python installer. It links the command into `~/bin` or `~/.local/bin` and copies
the hooks of the agents whose folders it finds (Claude Code, Codex, OpenCode v1
and v2, DSH). It never overwrites without a `.bak-<timestamp>`, never deletes
anything, and every hook is optional. Then point it at your notes:

```bash
export MEE_KNOW_DIR="$HOME/my-project/memory"
export MEE_KNOW_STATUS="$HOME/my-project/STATUS.md"
mee-know context "how does the widget behave when there is no space?"
```

Manual install, if you prefer:

```bash
git clone https://github.com/mee-ware/mee-know.git
cd mee-know
export PATH="$PWD/bin:$PATH"
python3 scripts/install.py --check    # what is installed, and whether it drifted
bash scripts/check.sh                 # secret scan + ruff + test suite
```

The exact JSON to register for Claude Code and Codex, the OpenCode plugin
folders and the DSH profile are in [hooks/README.md](hooks/README.md).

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
     +-- triggers     whole notes whose literal trigger appears in the question (max 3)
     +-- results      RRF of BM25, keywords and local embeddings, up to 6 files with path and line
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

--- STATUS (recent sections of MEE_KNOW_STATUS, with the asked area) ---

## 2026-12-10 - Booking widget: "fully booked" case closed

Done: when the date has no space, the widget shows the chosen data and the
first free date, instead of an empty grid.

--- RESULTS (2 file(s), with path and line) ---

booking/no-availability.md:9: When the chosen date has no space, the widget must not show an empty grid.
booking/closed-dates-by-hand.md:7: - A date closed by hand is a choice: skip it, without treating it as an error.
```

The area is the one named in the question ("booking: ..."). If you name none,
it is the area with the most results; if there are none, the last one used; if
there has never been one, `general` when the notes are not in subfolders.

Five things to know:

1. **The entry door is generated, not a file.** The engine reads each note's
   frontmatter (`title`, `description`, `aliases`) and builds the map. Nothing
   to maintain by hand.
2. **Search is BM25 plus local meaning, fused by rank.** A SQLite index
   (`index.db`) scores the question in words; when the local embedding endpoint
   answers, the BM25, keyword and semantic ranked lists are merged with
   Reciprocal Rank Fusion (k=60), so no magic score weights need tuning. Long
   notes are embedded as overlapping chunks and their best chunk represents
   them. When the endpoint is off, words only. You can see what it found with
   `--explain`.
3. **Reuse per session.** `context` saves `{area, mtime, block, terms}` in
   `MEE_KNOW_STATE/sessions/<session>/last-block.json` (the default session
   keeps the flat `last-block.json`). On the next question it reuses the block
   when the area, the notes' modification stamp and the question's words are
   close enough; otherwise it searches again. Two agents no longer evict each
   other. When it reuses, it says so on stderr. Touch a note and the stamp
   changes, so the search runs again; the same happens when the saved block is
   older than `MEE_KNOW_MAX_AGE_DAYS` days.
4. **Nothing is written with `pickle`.** The index is SQLite, the saved block and
   the gate are JSON, and every write goes through a temporary file and
   `os.replace`, so a crash cannot leave a half-written state behind.
5. **The gate is optional.** With `mee-know gate` a hook can block edits until
   the agent has searched. The default does not block: the entry door in
   context is enough. `context` always exits 0, even on an empty folder.

## Configuration

Everything is environment variables, read once per run. The only one you must
set is `MEE_KNOW_DIR` (or have a `memory/` folder in the project, which is the
default). Values are also read from `~/.config/mee-know/env` (`KEY=VALUE`), so a
hook started by an already-running app still sees your configuration.

| Variable | Default | What it does |
| --- | --- | --- |
| `MEE_KNOW_DIR` | `./memory` | The folder of markdown notes. |
| `MEE_KNOW_STATUS` | `./STATUS.md` | The status file. If missing, the STATUS block is skipped. |
| `MEE_KNOW_STATE` | platform state dir | Where `index.db`, `sessions/<session>/last-block.json` and `gate.json` live. |
| `MEE_KNOW_ENV_FILE` | `~/.config/mee-know/env` | Extra `KEY=VALUE` configuration file. |
| `MEE_KNOW_SESSION` | `default` | Session name: one block per session instead of one shared block. |
| `MEE_KNOW_AREAS` | subfolders of `MEE_KNOW_DIR` | The areas, comma-separated. |
| `MEE_KNOW_MAX_AGE_DAYS` | `7` | A saved block older than N days is discarded and the search runs again. `0` disables the check. |
| `MEE_KNOW_MAX_BYTES` | `7500` | Byte cap of the whole block. Over the cap, sections are trimmed by priority (results last) and the block says what was left out. `0` removes the cap. The hooks read the same variable. |
| `MEE_KNOW_BRIEFING_BYTES` | `3000` | Byte cap of the marked briefing written into `AGENTS.md` / `CLAUDE.md` by `mee-know briefing`. |
| `MEE_KNOW_RESULT_FILES` | `6` | Files with results shown per block. |
| `MEE_KNOW_SOURCE_ROOT` | (empty) | Folder the files notes describe live in; relative `source:` paths are resolved from here and recorded in the note. |
| `MEE_KNOW_BACKEND` | `auto` | `auto` fuses BM25 with the embedding ranking when the endpoint answers; `grep` forces words; `semantic` forces the meaning ranking. |
| `MEE_KNOW_EMBED_URL` | `http://127.0.0.1:8000/v1/embeddings` | OpenAI-compatible endpoint of the local embedding model. |
| `MEE_KNOW_EMBED_MODEL` | `text-embedding-qwen3-embedding-0.6b` | Model name sent to the endpoint. |
| `MEE_KNOW_EMBED_KEY` | `mtplx` | Bearer key of the local endpoint. |
| `MEE_KNOW_EMBED_TIMEOUT_S` | `3` | Seconds before the search gives up on the endpoint and uses words. |
| `MEE_KNOW_EMBED_QUERY_INSTRUCTION` | `Given a question, retrieve relevant notes that answer it` | Qwen3 query-side instruction. Set it to an empty string to embed queries bare (other embedding models). |
| `MEE_KNOW_DEBUG` | (empty) | Print the counters (excluded notes, hashed sources) on stderr. |
| `MEE_KNOW_BIN` | `mee-know` | Path of the CLI, used by the hooks. |
| `MEE_KNOW_CHAT_URL`, `MEE_KNOW_CHAT_MODEL`, `MEE_KNOW_CHAT_KEY`, `MEE_KNOW_CHAT_TIMEOUT`, `MEE_KNOW_CHAT_MAX_TOKENS`, `MEE_KNOW_CHAT_NO_THINK` | (empty) | Only for the optional `ingest` command. |
| `MEE_KNOW_LOG_DIR` | `.mee-log` | Where `mee-know log` appends its file (a dot folder, never a note). |

## Commands

| Command | What it does |
| --- | --- |
| `mee-know context "<question>"` | Prints door + status + triggers + results. Never blocks, always exits 0. Reads the question from stdin when there is no argument. `--json` prints `{decision, area, block, results}`; `--explain` prints the decision and the counters as JSON on stderr. |
| `mee-know search "<query>"` | Search only: up to 20 lines from the matching files, with path and line. Opens the gate. |
| `mee-know gate [--session S]` | Exits 2 if this session has not searched yet. Optional. |
| `mee-know prompt` | Marks the session as "to search" (a hook may call it on every message). |
| `mee-know mark` | Marks the session as "searched". |
| `mee-know status` | Summary: notes folder, note count, areas, status file, state folder, session gate, last saved block. |
| `mee-know review [--ok]` | Optional human review: lists notes changed since your last confirmation, with date and title. Nothing is injected and nothing blocks. |
| `mee-know lint [--json]` | Checks the notes: broken and ambiguous `[[links]]`, missing name/title or description, duplicate names, orphan notes, exact backlinks, stale sources, unverifiable sources, regex-shaped triggers, OKF warnings. Exits 1 on broken/ambiguous links, missing frontmatter, duplicate names or stale sources; OKF warnings and backlinks are informational. |
| `mee-know link NOTE SOURCE` | Records in the note's frontmatter the file it describes (`source`), its sha256 (`source_hash`) and, for a relative path, the root used (`source_root`). When that file changes the note is stale and stays out of search. |
| `mee-know conflicts [FILE ...] [--recent] [--all]` | Lists notes similar to the given note (or to notes changed since the last check), so a contradiction is seen before it is forgotten. Read-only. |
| `mee-know pagine [AREA]` | Prints the static page of one area, built from the notes. |
| `mee-know log [message ...]` | Appends a dated line to `.mee-log/log.md`; with no message it shows the last lines. |
| `mee-know briefing [--write --file AGENTS.md] [--json]` | Prints or writes a bounded briefing between `MEE-KNOW:START/END` markers in an instructions file. Nothing outside the markers is touched; nothing is called by a hook. |
| `mee-know related NOTE [--limit 5] [--json]` | Obsidian-style related notes: cached chunk vectors when available, otherwise word overlap. Never calls the embedding endpoint. |
| `mee-know okf [--write] [--json]` | Previews the OKF v0.2 `index.md` catalog; `--write` writes it and appends one idempotent line to the reserved `log.md`. Hooks never call it. |
| `mee-know ingest FILE` | Optional and off by default: asks a chat model to turn one source file into notes. Needs `MEE_KNOW_CHAT_URL` and `MEE_KNOW_CHAT_MODEL`. |

## Always-on notes (trigger)

A note can ask to be injected whole whenever a phrase shows up:

```
trigger: deepseek|openrouter|max_tokens
```

The trigger is matched **literally**, without a regex engine: the phrases are
split on `|` and searched for in the folded question, so no note can make the
CLI spin (`(a+)+$` in a trigger used to cost 21 seconds; now it is a string
search). The cost is bounded three ways: 4,000 characters per triggered note, at
most 3 triggered notes, 6,000 characters of trigger text in one block. When the
question matches, the note goes in before the results, no search needed. No
match, no cost. `mee-know lint` warns when an old trigger looks like a regex, so
you can rewrite it as a plain phrase.

## Notes that follow their source

A note can be tied to the file it describes:

```
mee-know link memory/rules/discount.md src/lib/slots.ts
```

This writes `source:`, `source_hash:` (the sha256 of the file) and, for a
relative path, `source_root:` in the note's frontmatter. On every search the
hash is checked, with three guards:

- **stat first.** A FIFO, a device or a directory is never opened; it is
  reported as unverifiable, not as stale.
- **one hash per change.** The index remembers `(mtime_ns, size, sha256)`; while
  the first two hold, the file is not read again. Five notes following one file
  cost one hash, and an unchanged source costs none.
- **nothing huge.** A source over 32 MB is unverifiable, not read.

When the file changed or disappeared the note is stale, stays out of the block
and its map, and `mee-know lint` lists it. Run `mee-know link` again after
reading the note and rewriting it. (Idea from Flint, see CREDITS.md.)

## OKF v0.2 frontmatter (optional)

Notes stay plain markdown, but they can also carry the OKF v0.2 fields alongside
`title` / `description` / `aliases`: `type`, `tags`, `status`, `stale_after`,
`generated`, `verified` and `sources[]`. The parser is a small, stdlib-only,
indentation-aware subset of YAML and never raises on malformed input.

- `status: deprecated` (and the older `superseded`) keeps a note out of the
  block; a past `stale_after` does too and appears in `--explain`.
- `verified` gives a trust tier: `unverified` < `machine-confirmed` <
  `human-reviewed`. It is a tie-breaker in rank fusion, not an authority claim.
- `mee-know lint` reports missing `type`, bad `status`, bad `stale_after` and
  bad `verified` entries as **informational warnings**, so old notes keep
  working. `mee-know okf` previews the reserved `index.md` catalog, and
  `mee-know okf --write` writes it plus one idempotent `log.md` line. Those two
  root names are reserved and are never indexed or linted as notes.

See the frontmatter example in [docs/TUTORIAL.md](docs/TUTORIAL.md).

## Byte cap of the injected block

`context` prints at most `MEE_KNOW_MAX_BYTES` UTF-8 bytes (7500 by default). The
trimming is by priority, not by cutting the tail: trigger text shrinks first,
then trigger notes are dropped, then map lines, then the status, and the results
are trimmed last — a block without results is worse than no block. Whenever
something is left out the block says so in-band
(`(mee-know: left out … say that you did not see them.)`) and ends with a marker
line, so the model never answers from a document it did not see. The hooks cap
their own output at the same number, at a line boundary.

## Optional: human review

Rules change daily. `mee-know review` shows the notes written since the last time
you looked (path, date, title); `mee-know review --ok` marks them as seen. It is
optional: nothing is injected, nothing blocks, and the hooks never wait for a
human.

### Contradictions: similar notes at save time

Superseding is explicit: the new note is written first, the old one gets
`status: superseded` in the same change with a date and a pointer, and search
skips it. To catch an implicit contradiction earlier, `mee-know conflicts <file>`
lists the notes that talk about the same things as the note just written, with
the words they share; `mee-know conflicts` checks the notes changed since the
last check and `mee-know conflicts --all` checks every note. It only flags
candidates: the model or the person reads them and, if one contradicts, marks the
old note superseded. With the `controlla-simili.py` hook in Claude Code the check
runs by itself after Write or Edit on a note.

## Keeping the notes healthy: lint and log

`mee-know lint` reports broken and ambiguous `[[links]]`, notes without
name/title or description, duplicate names, orphan notes, exact backlinks, stale
and unverifiable sources, regex-shaped triggers, and informational OKF warnings. A bare `[[Title]]` that matches two notes is
an error, not a coin toss: link by path (`[[booking/title]]`) to say which one
you mean. Orphans are warnings (many notes are old and never linked); broken
links, ambiguous links, missing frontmatter, duplicate names and stale sources
make it exit 1, so it can run in a check. `mee-know log "ingest article"`
appends a dated line to `.mee-log/log.md`, which stays out of the note map.

### Optional: ingest with a local model

`mee-know ingest fonte.md` reads one source file, asks an OpenAI-compatible chat
endpoint to write 2-3 markdown notes with frontmatter, writes the new files and
appends a log line. It is off unless `MEE_KNOW_CHAT_URL` and
`MEE_KNOW_CHAT_MODEL` are set; for a local reasoning model set
`MEE_KNOW_CHAT_NO_THINK=1`. The generated notes still need a look and
`mee-know lint`. A local model is enough; no cloud service is required.

## Hooks

Thin adapters, one job: run `mee-know context -- "<prompt>"` before the model
answers and put the block in front of it. They cover Claude Code, Codex,
OpenCode (v1 and v2) and DeepSeek Harness. They only ever *add* context; none of
them can block a tool call. Each is silent on failure (missing CLI, non-zero
exit, empty output, timeout): the turn goes on exactly as it was without the
block. The `--` matters: a prompt that starts with a dash ("-f does what?") is a
question, not a flag, and never turns into `argparse` help text.

```bash
python3 scripts/install.py             # the hooks for the agents it finds
python3 scripts/install.py --check     # are they installed, and do they match?
python3 hooks/claude-code/kb-context.py < event.json    # try one by hand
```

Details, the JSON for `settings.json` and `hooks.json`, and the optional hooks
are in [hooks/README.md](hooks/README.md). One of them, the Stop hook that turns
a finished exchange into notes, is **not** installed by default: it sends the
last question and answer to the Groq API. See [SECURITY.md](SECURITY.md).

## Agents without hooks: VS Code, briefing, skill, Obsidian

The model is CLI-first, **no MCP**: tool definitions and round-trips cost
permanent tokens, so every adapter below runs `mee-know` as a command. VS Code
has no pre-answer hook API, and its [Chat Participant API is deprecated and not
supported in the Copilot harness](https://code.visualstudio.com/api/extension-guides/ai/chat)
(18/11/2026). So VS Code gets a small extension, not an MCP server.

- **[`extensions/vscode/`](extensions/vscode/README.md)** — plain CommonJS, no
  npm dependencies, no build step. Four commands: open chat with the block
  prefilled (`workbench.action.chat.open` with `{query, isPartialQuery}`), show
  the block in an editor, refresh the briefing, show status. The CLI is spawned
  with `shell: false`, the block is capped at `MEE_KNOW_MAX_BYTES` and the
  process is killed at `mee-know.timeoutMs`; failures are silent, like a hook.
  It is a one-keystroke adapter: you invoke it, because VS Code offers no
  automatic injection point. Install with `python3 scripts/install.py --vscode`
  (and `--skill` for the personal skill). Zero-code fallback: copy
  `extensions/vscode/examples/copilot-instructions.md` and `tasks.json`; that
  depends on the agent following instructions, so it is less reliable.
- **`mee-know briefing --write --file AGENTS.md`** — writes rules, areas, status
  and the note map between `<!-- MEE-KNOW:START -->` / `<!-- MEE-KNOW:END -->`
  in `AGENTS.md`, `CLAUDE.md` or `.github/copilot-instructions.md`. Bounded by
  `MEE_KNOW_BRIEFING_BYTES` (3000), idempotent, and only the marked section
  changes. In VS Code, enable `chat.useAgentsMdFile` for `AGENTS.md`.
- **`skills/mee-know/SKILL.md`** — an Agent Skill teaching when and how to call
  the CLI. Loaded on demand, so it costs nothing until it is relevant. The VS
  Code extension registers its byte-identical copy via the `chatSkills`
  contribution point (VS Code 1.109+); a test prevents drift. For project use,
  copy the folder to `.github/skills/mee-know/`.
- **[Obsidian as a vault](docs/OBSIDIAN.md)** — point `MEE_KNOW_DIR` at a vault
  folder. `[[links]]`, `aliases` and YAML properties already work; `.obsidian/`
  is in `SKIP_DIRS`, `lint --json` now returns exact `backlinks`, and
  `mee-know related` gives Smart-Connections-style related notes from cached
  chunk vectors or word overlap, with no plugin and no MCP dependency.

## The full system: local embeddings

When the warehouse grows (thousands of notes, sessions, code), an index goes
behind the notes, without touching them:

- **Chunk vectors** live in the `vectors` table of `index.db` and are rebuilt
  only when a note changes; no search service in between, no `.npz`, no numpy.
- **Qwen3-Embedding-0.6B** (Apache-2.0): the embedding model we picked, 1024
  dimensions, a little over 1 GB, served locally by an OpenAI-compatible
  endpoint (MTPLX on Apple Silicon, Ollama, LM Studio, or a cloud service). It
  is the pick of the moment, not a requirement: any embedding model that
  endpoint serves can take its place without touching mee-know or your notes.
- **Reciprocal Rank Fusion** (k=60) replaces score-normalisation weights:
  BM25, keyword hits and the chunk ranking each contribute a rank-based share.
  OKF trust tiers (human-reviewed > machine-confirmed > unverified) break ties.
- **Supabase/Postgres with pgvector** was an early hosted experiment. It is not
  part of the engine, not installed and not required: the index is local SQLite.

The rule: notes stay markdown, the index is replaceable, the LLM is optional.
The brain is the warehouse, not the engine that searches it. The full
walkthrough — how to serve the embeddings locally, how to measure before you
trust it — is in [docs/TUTORIAL.md](docs/TUTORIAL.md).

## Honest limits

- **The word search alone can miss paraphrases.** BM25 cuts the question into
  words: on the current 42-note / 122-question corpus, words-only finds 85/122
  top-1 and 119/122 in the top-40. That is why notes have `aliases` and why an
  embedding ranking can be fused with the words; RRF fusion with a local dense
  endpoint did not raise top-1 here (85), it only changed the middle ranks.
- **No relevance floor.** All 20 don't-know traps in the 2027-01 corpus got at
  least one weak result on every backend, because a shared word is enough for a
  BM25 hit and RRF only reorders lists. Saying "I don't know" is currently up to
  the rule in the entry door, not to a score threshold.
- **Embeddings are local and optional at runtime.** Vectors sit in the index and
  are rebuilt only when a note changes. When the endpoint is off or slower than
  `MEE_KNOW_EMBED_TIMEOUT_S`, mee-know falls back to words only.
- **Reuse is keyed on area + notes stamp + question similarity.** A question very
  close to the previous one can get the previous results; touch a note or change
  the words and it searches again. Sessions keep separate blocks.
- **No network** unless you install the optional Stop hook or point
  `MEE_KNOW_EMBED_URL`/`MEE_KNOW_CHAT_URL` at a server that is not localhost.
  No telemetry, ever.
- **The gate is a courtesy, not a security.** An agent that does not use the
  hook ignores the gate. It reminds, it does not prevent. And `context` does not
  open the gate by itself: `search` or `mark` does.
- **It does not remove bugs.** It removes blind edits and repeated searches.
  Tests are still necessary.
- **Implicit contradictions are flagged, not judged.** `mee-know conflicts`
  points at the notes that overlap with a new note using the words and the local
  embeddings; it does not read them with a model. Deciding whether the old note
  is now wrong, and marking it superseded, is still the job of the person or the
  agent.
- **The memory belongs to whoever writes it.** A badly written note is noise in
  every answer. Better a few short notes than an archive.
- **Requirements:** the CLI needs Python 3.9+ and nothing else; the OpenCode and
  DSH hooks are JavaScript and run in the agent's own Node runtime.

## Security

Notes enter the model's context, so they end up in session logs and often in the
repository: no keys, no private machine paths, no real customer data — only fake
examples. `bash scripts/check.sh` scans the tree for secrets and private paths,
runs `ruff` when it is installed, and then the test suite. Full policy, including
the one component that sends anything off the machine, is in
[SECURITY.md](SECURITY.md).

## Tutorial

The complete guide — why it exists, the architecture, install, hooks, the local
Qwen embeddings, how to measure — is in [docs/TUTORIAL.md](docs/TUTORIAL.md).
The blocked-tool contract and the note format are in
[docs/CONTRACT.md](docs/CONTRACT.md).

## Credits

v1.9 uses no third-party libraries: Python standard library only. The entry-door,
status-log and date-rule ideas come from the
<a href="https://github.com/kvsdileep/company-brain-starter-kit">Company Brain
Starter Kit by Dileep</a> (MIT); the architecture idea from OKF (Open Knowledge
Format, Google Cloud). <a href="https://github.com/rohitg00/agentmemory">Agent
Memory</a> (Apache-2.0) was the external search service we used until
18/12/2026, and we no longer do. The wiki-maintenance loop (ingest, query, lint,
index, log) is inspired by Andrej Karpathy's "LLM Wiki"
(https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). The
embedding model is Qwen3-Embedding-0.6B (Apache-2.0) served through a local
OpenAI-compatible endpoint. Ideas from the Karpathy LLM Wiki thread: Alireza
Abbasi (RDASE, Desk) and RealMonoid (sources and contradictions).

With thanks to JustVugg for [Flint](https://github.com/JustVugg/flint)
(Apache-2.0): notes that follow their source and the byte cap of the injected
block come from its ideas (v1.8); the v1.9 audit that produced the stat-first
source check, the per-session block and the single-pass index was run with
Arena.ai, on the patterns of gptme, ripgrep, llm, dataview and
python-frontmatter. Full list in [CREDITS.md](CREDITS.md).

## How it was built

The first version was written with Claude (Claude Code). Most of the later work
was with DeepSeek; Codex had a smaller part, and Gemini too. The v1.9 rewrite and
its test suite were done on Arena.ai. The code is plain Python and checks itself
with `bash scripts/check.sh` (CI runs it on Python 3.9, 3.11 and 3.13 on Linux,
macOS and Windows).

## License

MIT for the mee-know code. Third-party parts keep their own license.

## Contributors

- Claude Code (Anthropic)
- DeepSeek
- OpenMausBot
- Codex (OpenAI)
- Freehand
- Arena.ai (independent review and fixes, December 2026)
