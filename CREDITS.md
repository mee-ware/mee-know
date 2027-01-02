# Contributors

- Claude Code (Anthropic)
- DeepSeek
- OpenMausBot
- Codex (OpenAI)
- Freehand
- Arena.ai (independent review and fixes, December 2026)

# Credits

Rule: a project appears here only if its code is really present in this
repository, or it is clearly marked as inspiration / part of the optional full
system that v1.0 does not call. Every link and license below was checked
against the project's own page on 2026-12-14.

## Inspiration met later: Company Brain Starter Kit

- **Project:** https://github.com/kvsdileep/company-brain-starter-kit
- **Author:** GitHub user kvsdileep (Dileep) — **License:** MIT
- **mee-know was born as it is.** The notes, the entry door, the status block,
  BM25 search with reuse (originally grep), the four hooks and just-in-time injection already
  existed as its own design. Later, in a workshop, we met Dileep's Company
  Brain Starter Kit, and it gave us inspiration to add a few parts (ideas
  only: no code, file or spec text was copied):
  - every fact, decision and note carries a source and a date;
  - a session log that records what happened;
  - house rules that agents never break;
  - "rewrite, don't append" when a note changes.
- **The lasting difference: ours is proactive.** A starter kit is a brain you
  query when you remember to; mee-know's hooks run at every message and put
  the matching notes in front of the model before it answers, so the agent
  does not have to ask for them.

## Ideas from the Karpathy LLM Wiki thread

- **Alireza Abbasi** — GitHub user alirezabbasi, https://github.com/alirezabbasi/rdase — RDASE (Repository-Driven Agentic Software Engineering) and its **Desk**: one Markdown file (desk/START.md) with the task, what done looks like, links to decisions, tests and evidence, and the next step. In mee-know the Desk sits at the top of the always-injected status block, rewritten at each step. Inspiration only, no code copied. No standard license declared on the repository.
- **RealMonoid** — GitHub user RealMonoid, comment on the same gist — his four problems (knowledge drift and circular evidence, contradictions as knowledge, connections across disciplines, a high search score does not mean an answer): led to note type and source fields (an AI synthesis never counts as evidence) and to keeping explicit superseding beside candidate contradictions flagged at save time. Inspiration only, no code copied.

## Part of the OpenMausBot system

- mee-know is developed and run inside **OpenMausBot**, the person's own agent
  app. It is not a third-party dependency — v1.0 imports nothing from it — so
  it is listed here for provenance, not as a library.
- The hooks are installed and tested inside OpenMausBot (the OpenCode hook is
  proven running there; see the repository history), and OpenMausBot's bots
  work with the block that mee-know injects. In this system the knowledge
  base and OpenMausBot are the same setup.

## Optional semantic backend (local embeddings, called by the code today)

The default backend is `auto`: mee-know computes one embedding per note chunk
through an OpenAI-compatible endpoint, saves them in the `vectors` table of
`index.db` (SQLite, in the state directory), and fuses the meaning ranking with
BM25 words by Reciprocal Rank Fusion (k=60); when the endpoint does not answer
it uses words only. Queries carry the Qwen3 `Instruct:`/`Query:` prefix,
documents are embedded bare. `MEE_KNOW_BACKEND=semantic` forces the meaning
ranking; `grep` skips it.

- **Agent Memory** — https://github.com/rohitg00/agentmemory — Apache-2.0.
  The external local search service we used until 18/12/2026; removed from
  mee-know on that date. Listed here for provenance only: the code no longer
  calls it.
- **Qwen3-Embedding-0.6B** — https://huggingface.co/Qwen/Qwen3-Embedding-0.6B
  — Apache-2.0, 1024 dimensions (as stated on the model card). Served locally
  through an OpenAI-compatible embeddings endpoint (MTPLX on Apple Silicon,
  Ollama, LM Studio or any compatible server). Any embedding model behind that
  endpoint can replace it; Qwen 0.6B is only the fast default we use on a Mac.

## With thanks: Flint

- **Flint** — https://github.com/JustVugg/flint — by JustVugg — Apache-2.0,
  Copyright 2026 JustVugg. Read on 25/12/2026 at commit 610f68a.
  Thank you to its author: two ideas of Flint live in mee-know since v1.8
  (25/12/2026), ideas only and our own code, nothing copied. A memory tied to
  the file it describes, skipped when that file changes (our `source` /
  `source_hash` frontmatter, `mee-know link` and the stale check in `lint`),
  and a byte cap on what goes into the context (our `MEE_KNOW_MAX_BYTES`).

## Also inspired by

- **Open Knowledge Format (OKF)** — Google Cloud, spec v0.1 published in June
  2026: https://github.com/GoogleCloudPlatform/knowledge-catalog/tree/main/okf
  — authoritative knowledge as plain markdown in git, kept separate from RAG.
  The idea at the center of the architecture; nothing was copied from the spec.

## Used by the code in this repository (v1.9)

- **Python 3.9+ standard library only** (PSF License): the `src/mee_know/`
  package (SQLite through `sqlite3`, JSON, `urllib`, `hashlib`), the launcher and
  the Python hooks. Checked: every import under `src/`, `bin/`, `hooks/`,
  `scripts/` and `tests/` is standard library. The development tools (ruff,
  pre-commit, gitleaks) are not imported by the code and are not installed by
  it.
- **Node.js standard library only**: the JavaScript hooks import only
  `node:path`, `node:child_process`, `node:fs`, `node:url`.
- No third-party package and no network call: v1.0 opens no socket and no
  HTTP endpoint (checked in the code). The embedding endpoint, when configured,
  is the local OpenAI-compatible server; when it is off the search uses words
  only (BM25).

## Hooks written against public agent APIs (none of their code is included)

- **Claude Code** — `UserPromptSubmit` hook, in `hooks/claude-code/`.
- **Codex** — the same hook with Codex paths, in `hooks/codex/`.
- **OpenCode** — https://github.com/anomalyco/opencode — plugin on the
  `chat.message` event, in `hooks/opencode/`. License: see their repository.
- **DeepSeek Harness (DSH)** — plugin on the `llm/stream` event, in `hooks/dsh/`.
- These same hooks are what **OpenMausBot**'s bots run with — see the section
  above.

## The v1.9 audit: defects fixed from other projects' patterns

The 1.9 rewrite came out of two audits run with **Arena.ai**, which read these
projects' code and reported the patterns that mee-know then adopted. No code was
copied; every item below is a pattern, reimplemented with the standard library.

- **gptme** (https://github.com/gptme/gptme, MIT) — `gptme/util/context.py`:
  `stat()` before reading and refusing non-regular files; a budget enforced
  *before* each item is added; an in-band "these were left out" message. Source
  of the FIFO fix and of the "say what you dropped" line.
- **ripgrep** (https://github.com/BurntSushi/ripgrep, MIT/Unlicense) —
  `crates/ignore/src/walk.rs`: skip non-regular files at the walk, not when
  reading.
- **llm** (https://github.com/simonw/llm, Apache-2.0) —
  `llm/embeddings.py`: select the rows whose content hash is already stored and
  embed only the missing ones. Source of the `(mtime_ns, size, digest)` cache.
- **dataview** (https://github.com/blacksmithgu/obsidian-dataview, MIT) —
  `src/data-index/resolver.ts` and `src/data-import/persister.ts`: one
  `resolveRelative(source.path, originFile)` resolution point and an explicit
  `Result.failure` for unresolved links. Source of the single `resolve_source()`
  and of the ambiguous-link error.
- **python-frontmatter** (https://github.com/eyeseast/python-frontmatter, MIT) —
  strip and normalise before parsing: the BOM/CRLF tolerance.
- **platformdirs** (https://github.com/platformdirs/platformdirs, MIT) — the per
  platform state directory, reimplemented in `config.default_state_dir()` to stay
  standard-library only.
- **claude-code-hooks-mastery** (https://github.com/disler/claude-code-hooks-mastery,
  MIT) — validate the prompt, keep the state per session, bound the subprocess
  with a timeout, fail silent.
- **sqlite-utils** (https://github.com/simonw/sqlite-utils, Apache-2.0) and
  **sqlite-vec** (https://github.com/asg017/sqlite-vec, Apache-2.0/MIT) — the
  argument that the index belongs in SQLite (and later in a vector extension),
  not in a pickle. mee-know uses plain SQLite with blobs.
- **ruff** (https://github.com/astral-sh/ruff, MIT), **gitleaks**
  (https://github.com/gitleaks/gitleaks, MIT) and **pre-commit**
  (https://github.com/pre-commit/pre-commit, MIT) — the lint and secret-scan
  gates in `.pre-commit-config.yaml` and CI. Development tools only.

**Flint** by JustVugg (https://github.com/JustVugg/flint, Apache-2.0) gave the
v1.8 ideas that 1.9 keeps and hardens: notes that follow their source, and a byte
cap on the injected block. The 1.9 work made the source check `stat`-first,
recorded the root used, cached the digest on mtime + size, and turned the cap
into a priority trim that says what it dropped.

## Inspiration

- **Engram** by beelito — https://github.com/beelito/engram-mind (MIT). The
  saved word index, rebuilt only when a note changes, and the idea of a small
  recalled block were taken from its measured approach. Its README and site
  gave the benchmark we ran on our own notes.

## License

MIT for the mee-know code. Every project listed above keeps its own license
and authorship.

- LLM Wiki by Andrej Karpathy (https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f): idea for the maintenance loop (ingest, query, lint, index, log) behind `mee-know lint` and `mee-know log`.
