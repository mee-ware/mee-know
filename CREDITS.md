# Credits

Rule: a project appears here only if its code is really present in this
repository, or it is clearly marked as inspiration / part of the optional full
system that v1.0 does not call. Every link and license below was checked
against the project's own page on 2026-12-14.

## Inspiration consulted later: Company Brain Starter Kit

- **Project:** https://github.com/kvsdileep/company-brain-starter-kit
- **Author:** GitHub user kvsdileep — **License:** MIT (verified on the repo page)
- **The base came first.** mee-know's core — entry door, status block, grep
  search with reuse, the four hooks, just-in-time injection — and the plan for
  the full system (Agent Memory + local Qwen embeddings) were already built
  before this kit was ever opened: the repository history shows the initial
  scaffold and the v0.2 features predating the kit. The kit is not the origin
  of the system, only a later inspiration.
- The kit was consulted afterwards (2026-12-12) and only a few small ideas
  were taken from it (ideas only — no code, file or spec text was copied):
  - every fact, decision and note carries a source and a date;
  - a session log that records what happened;
  - house rules (norms) that agents may never break;
  - "rewrite, don't append" when a note changes.
- **The real difference: ours is proactive.** A starter kit is a passive brain
  you query when you remember to; mee-know's hooks run at every message and
  inject the matching notes into the context before the model answers. The
  agent never has to ask for them.

## Part of the OpenMausBot system

- mee-know is developed and run inside **OpenMausBot**, the person's own agent
  app. It is not a third-party dependency — v1.0 imports nothing from it — so
  it is listed here for provenance, not as a library.
- The hooks are installed and tested inside OpenMausBot (the OpenCode hook is
  proven running there; see the repository history), and OpenMausBot's bots
  work with the block that mee-know injects. In this system the knowledge
  base and OpenMausBot are the same setup.

## Engine of the optional full system (documented for 1.1 — NOT called by the v1.0 code)

v1.0 ships with keyword `grep` only (`MEE_KNOW_BACKEND=grep`). The semantic
layer below is the documented optional backend
(`MEE_KNOW_BACKEND=agentmemory`, arriving in 1.1); nothing in this repository
imports or calls it today.

- **Agent Memory** — https://github.com/rohitg00/agentmemory — Apache-2.0
  (verified on the repo page). Local memory server with semantic smart-search;
  mee-know would talk to it over its HTTP API or CLI, not by importing code.
  Without it, the semantic search of the full system does not answer.
- **Qwen3-Embedding-0.6B** — https://huggingface.co/Qwen/Qwen3-Embedding-0.6B
  — Apache-2.0, 1024 dimensions (as stated on the model card). Served locally
  through an OpenAI-compatible embeddings endpoint (MTPLX on Apple Silicon,
  Ollama, LM Studio or any compatible server). Any embedding model behind that
  endpoint can replace it; Qwen 0.6B is only the fast default we use on a Mac.

## Also inspired by

- **Open Knowledge Format (OKF)** — Google Cloud, spec v0.1 published in June
  2026: https://github.com/GoogleCloudPlatform/knowledge-catalog/tree/main/okf
  — authoritative knowledge as plain markdown in git, kept separate from RAG.
  The idea at the center of the architecture; nothing was copied from the spec.

## Used by the code in this repository (v1.0)

- **Python 3.10+ standard library only** (PSF License): the `bin/mee-know`
  CLI and the Python hooks. Checked: every import under `bin/`, `hooks/`,
  `scripts/` and `tests/` is standard library.
- **Node.js standard library only**: the JavaScript hooks import only
  `node:path`, `node:child_process`, `node:fs`, `node:url`.
- No third-party package and no network call: v1.0 opens no socket and no
  HTTP endpoint (checked in the code). Search in v1.0 is local `grep`.

## Hooks written against public agent APIs (none of their code is included)

- **Claude Code** — `UserPromptSubmit` hook, in `hooks/claude-code/`.
- **Codex** — the same hook with Codex paths, in `hooks/codex/`.
- **OpenCode** — https://github.com/anomalyco/opencode — plugin on the
  `chat.message` event, in `hooks/opencode/`. License: see their repository.
- **DeepSeek Harness (DSH)** — plugin on the `llm/stream` event, in `hooks/dsh/`.
- These same hooks are what **OpenMausBot**'s bots run with — see the section
  above.

## License

MIT for the mee-know code. Every project listed above keeps its own license
and authorship.
