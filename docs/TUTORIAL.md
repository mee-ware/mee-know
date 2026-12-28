# mee-know — the complete tutorial

This guide explains how mee-know works, why it exists, how to install it, and
how to add the semantic layer (local Qwen embeddings) when the
warehouse grows. The v1.0 in this repo is deliberately lean: grep, zero
dependencies. Everything else is optional and only turns on when you need it.

## 1. Why it exists

The warehouse was there. Notes, decisions, bugs already solved, the whys: all
written. And yet every model started from zero: it rewrote the wheel, spent
tokens, and the next model repeated the same mistake.

The problem was never the prompt. It is that the warehouse never reaches the
model at the moment it decides. mee-know was built to put it there: an entry
door, the status of the work, the pieces that match the question — before the
model answers. Once, the same for every model.

The method comes from two recent ideas:

- **OKF, Open Knowledge Format** (Google Cloud, June 2026): authoritative
  knowledge lives in markdown files with frontmatter, inside git. No
  embeddings, no similarity, no index to rebuild: the agent reads the approved
  file and gets the exact answer.
- **RAG** for everything else: messages, sessions, uncurated notes. Here
  similarity helps, but alone it is not enough.

The right architecture is the mix: OKF for the facts that must be exact, RAG
for the rest, and a router that chooses. When the warehouse grows, hybrid
search (exact words + vectors, e.g. BM25 + pgvector on Supabase) is the fast
part.

## 2. The three parts

1. **The notes (OKF).** Markdown files in a folder, with `title` /
   `description` / `aliases` frontmatter. One note per concept. Old notes are
   never deleted: they are rewritten or marked as superseded.
2. **The status.** A `STATUS.md` file with the most recent sections on top:
   what was done, what remains, what is open. It is the session log the model
   reads first.
3. **The search.** `mee-know context "<question>"` builds the block: entry
   door (rules, areas, map of the notes), first two sections of `STATUS.md`,
   grep hits. If area, folder and question do not change, it reuses the block:
   zero wait, zero wasted tokens.

Everything lives in **git**: every change has a history, an author, a date.
No hosted database, no account, no SaaS.

## 3. v1.0: BM25 words + local embeddings, zero dependencies

The CLI is Python 3.9+, standard library only. It needs no hosted service and
sends nothing off the machine. Search is BM25 over a saved word index, fused
with a local Qwen3-Embedding 0.6B ranking when the local OpenAI-compatible
endpoint answers; when the endpoint is off, it uses words only. There is no
index daemon: the word index and the note vectors are rebuilt only when a note
changes. Results stay readable (file and line).

Declared limit: a question with the wrong words can miss the note without the
embedding ranking. That is what the `aliases` frontmatter is for.

## 4. Quickstart

```bash
git clone https://github.com/mee-ware/mee-know.git
cd mee-know
export PATH="$PWD/bin:$PATH"
export MEE_KNOW_DIR="$PWD/examples/memory"
export MEE_KNOW_STATUS="$PWD/examples/STATUS.md"
mee-know context "booking with no availability"
```

Then, on your real warehouse:

```bash
export MEE_KNOW_DIR="$HOME/my-warehouse"
export MEE_KNOW_STATUS="$HOME/my-warehouse/STATUS.md"
mee-know context "how do we publish to Cloudflare?"
```

The hooks for the agents (Claude Code, Codex, OpenCode, DSH and Freehand):

```bash
python3 scripts/install.py --dry-run    # what it would write
python3 scripts/install.py --selftest   # install + self-test, then see hooks/README.md
```

The installer copies the hooks to `~/.claude/hooks/`, `~/.codex/hooks/`,
`~/.config/opencode/plugin/` (v1) and `~/.config/opencode/plugins/mee-know/`
(v2), and `~/.dsh/plugins/mee-know/`, always with a backup. Freehand uses its prompt hook (`~/.freehand/hooks/user-prompt.py`) and `~/bin/kb-context`: point `~/bin/kb-context` at `mee-know context "$@"`. For Claude Code and
Codex the copied file must also be registered on the `UserPromptSubmit` event —
the ready JSON is in `hooks/README.md`. Prefer `MEE_KNOW_BIN` or `bin/` on the
PATH if you copy hooks elsewhere.

The checks:

```bash
bash scripts/check.sh
```

### Keeping the notes healthy: lint, log and optional ingest

```bash
mee-know lint                  # broken links, missing name/title or description, duplicate names, orphans
mee-know lint --json           # the same as one JSON object
mee-know log "ingest article"  # append a dated line to .mee-log/log.md
mee-know log                   # show the last lines of the log
```

`lint` exits 1 on broken `[[links]]`, missing frontmatter or duplicate names.
Orphan notes are only warnings. The log lives in `.mee-log/`, which starts with
a dot, so it never becomes a note.

`mee-know ingest fonte.md` is optional and off by default: it asks a local
OpenAI-compatible chat model to write 2-3 markdown notes from one source file.
Set `MEE_KNOW_CHAT_URL` and `MEE_KNOW_CHAT_MODEL` to turn it on; for a local
reasoning model also set `MEE_KNOW_CHAT_NO_THINK=1`. No cloud service and no
API key are needed. The generated notes still need a look and `mee-know lint`.

## 5. The full system (optional): local embeddings

When the warehouse grows (thousands of notes, sessions, code), an index goes
behind it, without touching the notes:

- **Note vectors** (`note-vectors.npz`): saved next to the state and rebuilt
  only when a note changes. No search service in between: mee-know computes the
  embedding and ranks the notes itself.
- **Qwen3-Embedding-0.6B** (Apache-2.0): the embedding model, 1024 dimensions,
  served locally by an OpenAI-compatible endpoint — in our setup MTPLX/MLX on
  `:8000`. It weighs a little over 1 GB: it fits comfortably on an M2 Pro.
- **MTPLX**: the local model server on Apple Silicon (chat and, in our setup,
  embeddings). Optional: no LLM is needed for search.
- **Supabase/Postgres** (free tier, 500 MB): the hosted alternative to the local
  index, with pgvector and hybrid BM25 + vector search.

The rule: the notes stay markdown, the index is replaceable, the LLM is
optional. The brain is the warehouse, not the engine that searches it.

In mee-know the word search is BM25, and when the embedding endpoint answers
its ranking is fused with the words (`MEE_KNOW_BACKEND=auto`); `grep` forces
words only, `semantic` forces the meaning ranking. Until 18/12/2026 we used
Agent Memory as an external search service; we removed it and the search now
runs in-house.

### Serving the embeddings locally with MTPLX

MTPLX is our local server on Apple Silicon. The commands:

```bash
mtplx setup                 # prepare the model cache
mtplx start                 # interactive setup: pick model and mode
mtplx serve --model <id>    # OpenAI/Anthropic-compatible server
mtplx ask "hi"              # a quick test
```

Models live in `~/.mtplx/models`. The Qwen embedding is served on an
OpenAI-compatible endpoint (`/v1/embeddings`); in our setup it answers on
`:8000` as `text-embedding-qwen3-embedding-0.6b`, 1024 dimensions. Without
MTPLX, any compatible endpoint works: Ollama, LM Studio, or a cloud service.

### The optional local LLM

Search needs no LLM. If you want a local model to read the block and answer,
that is fine too: in our case MiMo served by MTPLX, all on the Mac. A small
multimodal model (text + images) can also read note screenshots. Benefits: no
API, no subscription, no data leaving. The drawback: a small model errs more
than a big one; that is why the memory stays the important part, and the model
is swapped when needed.

## 6. Measure, don't guess

Before changing anything, test with real questions on your own notes, and keep
some questions aside that you never tune on. Our latest run (19/12/2026): 185
notes and 112 paraphrased Italian questions, counting where the expected note
lands (top-1 / top-6 / top-40):

- word search only (BM25): 31 / 55 / 83
- words + local embeddings (Qwen3-Embedding 0.6B, fused with the words): 58 / 87 / 104

A block averages 746 tokens (down from 2,687) and the search takes about 114 ms
per question. We started from a plain note map in the prompt and an HTTP
search service (Agent Memory) and moved to in-house embeddings; the numbers,
the models we tried and the history are on the results page:
https://mee-ware.github.io/mee-know/ . Rerun the same test with
`scripts/misura-precisione.py` and your own questions file.

The trap test: three questions with a cited answer, two where the model must
say "I don't know". If it invents, the memory is not ready.

## 7. Costs

Zero. The notes, the Qwen 0.6B embedding, the hooks and the
agent all run on one Mac: no API, no subscription, nothing leaves the machine.
The only cost is the hardware you already have. On a newer Mac (M5 Pro and up)
there is more bandwidth and memory: you can keep a bigger embedding or a faster
local LLM, but the small Qwen is the baseline for everyone and the architecture
does not change.

### Contributors

- Claude Code (Anthropic)
- DeepSeek
- OpenMausBot
- Codex (OpenAI)
- Freehand

## 8. Credits

- **OKF, Open Knowledge Format** — Google Cloud, June 2026: authoritative
  knowledge in markdown inside git, separate from RAG.
- **Company Brain Starter Kit** by <a href="https://github.com/kvsdileep/company-brain-starter-kit">Dileep</a> (MIT): the entry door, the status log,
  the "source and date" rule, "rewrite, don't append". Ideas, not code.
- **Agent Memory** (<a href="https://github.com/rohitg00/agentmemory">github.com/rohitg00/agentmemory</a>, Apache-2.0): the external search service we used until 18/12/2026, then removed.
- **Qwen3-Embedding-0.6B** (Apache-2.0): the embedding.
- **MTPLX**: the local model server on Apple Silicon.

## 9. The method

Every morning I read the newsletters, stop at what interests me, try it on a
real case and measure it. If it works, it goes into the warehouse; if not, it
stays out. That is how we got to OKF, the small Qwen, the semantics + exact
words mix. Technology changes fast; the method doesn't: read, try, measure,
write.

The repo: `github.com/mee-ware/mee-know`.

## 10. Starting from zero: the questions we get asked

**Do I need an LLM or an embedding model?** Your agent already is the LLM. The
embedding model: for real use, yes. Word search alone finds the right note 1
time out of 8 in our test; the local Qwen3 embedding model 8 times out of 8.
mee-know runs without any model, but then expect it to miss.

**Where do my notes live?** In a folder on your disk, markdown files. Nothing
moves them, nothing uploads them.

**What if the agent ignores the hook?** Then it answers without the base. The
hook adds context, it cannot force a model. Measure it: ask a question only a
note can answer, and see whether the answer cites the note.

**How many notes before I need an index?** Until a search takes longer than a
second or the hits get noisy. For a few hundred notes, plain words are enough
and they never hallucinate.

**Does it work with the tool I already use?** Claude Code, Codex, OpenCode,
DeepSeek Harness and Freehand have a hook here. Nothing else is required.

**Can I use it at work?** MIT licence, no account, no key. No network calls
either, unless you install the optional Stop hook that sends an exchange to
Groq — it is not installed by default. Read `SECURITY.md` for what the hooks do
and do not do.

**Where do the ideas come from?** The notes, the entry door and the hooks
existed before Dileep's Company Brain Starter Kit. From that kit came four
ideas and no code: the entry door, the status log, the rule "source and date",
and "rewrite, do not append".

## 11. What changed in v1.9

The notes, the commands and the block look the same; the inside changed. The
short version, in the order the audit that produced it ranked the problems:

- **No `pickle`.** The word index lived in a pickled file in the state folder:
  anything that could write there could run code. It is now SQLite
  (`index.db`), and the saved block and gate are JSON written with
  `os.replace`. A planted `word-index.pkl` is inert (there is a test for it).
- **Triggers are literals.** `trigger:` used to be compiled as a regex, so one
  unlucky note (`(a+)+$`) made `context` spin for 21 seconds on a question full
  of a's. Phrases are now split on `|` and matched literally, capped at 3 notes,
  4,000 characters each and 6,000 in total. `lint` warns about regex-shaped
  triggers so you can clean them up.
- **A BOM or CRLF no longer costs a note its frontmatter.** Notes are read as
  `utf-8-sig` and normalised, so `status: superseded` and `source_hash` survive a
  Windows round-trip, and the source check is not silently disabled.
- **One pass over the notes.** The old index read each note many times per
  message; the new one reads it once (guarded by mtime + size), and not at all
  while nothing changed.
- **`source:` is `stat`ed first.** A FIFO in a note's `source:` used to hang
  `context` and `lint`; now only regular files are read, a file over 32 MB is
  unverifiable, the digest is cached on `(mtime_ns, size)`, and `link` records
  `source_root`, so bind and check resolve the same file.
- **The cap trims the right end.** Sections are trimmed by priority — trigger
  text, then trigger notes, then map lines, then status — and the results are
  trimmed last; whatever is left out is said in-band, so the model knows it did
  not see it. The hooks cap at the same byte count (7500 by default).
- **One block per session.** `MEE_KNOW_SESSION` gives each agent its own saved
  block, so two agents on one machine stop evicting each other's.
- **Links are unambiguous.** A bare `[[Title]]` that matches two notes is an
  error (`lint` exits 1), not a coin toss.
- **`--` and stdin.** A prompt starting with a dash is a question, not a flag:
  every hook calls `context -- "<prompt>"`, and `context` with no argument reads
  stdin.
- **`--explain`.** One JSON line on stderr says why the block is what it is: the
  decision, the terms, the counters, the notes left out, the sources hashed.
- **Packaging and CI.** `pyproject.toml` (standard library only, `mee-know`
  entry point), `ruff`, `pre-commit` with `gitleaks`, and CI on Python 3.9, 3.11
  and 3.13 for Linux, macOS and Windows.
- **One installer.** `scripts/install.py` holds the manifest; `install.sh` and
  `installa.sh` are wrappers. The old bash script could not find the OpenCode
  hooks after they moved into `v1/` and `v2/`.
- **The Stop hook is out of the default install.** It is the only component that
  sends conversation text off the machine (to Groq), so it lives in
  `hooks/optional/` and no manifest copies it.

Measured after the rewrite on 1,000 notes: the first index build takes about
1.25 s, a warm `context` with a new question about 0.17 s, a reused block about
0.09 s, and the index reads no note whose mtime and size have not changed. The test suite that proves the
paragraphs above is in `tests/test_v19_*.py`, one test per defect.
