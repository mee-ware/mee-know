# The memory that doesn't cost tokens

Every morning I read the newsletters. One brought me OKF, the Open Knowledge
Format from Google Cloud: authoritative knowledge in markdown files inside
git, no embeddings, no similarity. I tried it on my own case, it worked, and
mee-know was born.

## The problem: the rewritten wheel

The warehouse was there. Notes, decisions, bugs already solved, the whys: all
written. And yet every model started from zero. It rewrote the wheel, spent
tokens, and the next model repeated the same mistake. The problem was not the
prompt: it was that the warehouse never reached the model at the moment it
decides.

## The idea: OKF + RAG

Two memories, not one:

- **OKF**: the curated notes, markdown with frontmatter, inside git. For facts
  that must be exact: rules, formulas, procedures. The agent reads the approved
  file, it does no similarity.
- **RAG**: everything else, sessions, notes, code. Here similarity helps.

The mix is the architecture: OKF for precision, RAG for coverage, a router
that chooses. When the warehouse grows, hybrid search (exact words + vectors)
is the fast part.

## How it works

Before the model answers, mee-know puts three things in front of it: the entry
door (rules, areas, map of the notes), the status of the work, and the search
results. If area, folder and question do not change, it reuses the block: zero
wait, zero wasted tokens. Just in time, not preloaded. The notes live in git:
every change has a history.

The hooks are four: Claude Code, Codex, OpenCode, DeepSeek Harness. The memory
is one, the models are many.

## My case: an M2 Pro

Everything runs on my M2 Pro: the notes, the Qwen 0.6B embedding (1024
dimensions, a little over a gigabyte), MiMo as the talking model, MTPLX as the
local server. No API, no subscription, no data leaving: zero cost, full
privacy. The LLM is optional: search works without it too.

On a newer Mac there is more bandwidth and you can keep better models. But the
small Qwen is enough for everyone, and the architecture does not change. A
multimodal model (text + images) can also read screenshots.

## Where it comes from

It is not my invention: it is read and tested.

- **OKF**, Google Cloud, June 2026: knowledge in markdown, separate from RAG.
- **Company Brain Starter Kit** by Dileep (MIT): the entry door, the status log,
  "source and date", "rewrite, don't append". Ideas, not code.
- **Agent Memory** (Apache-2.0) and **Qwen3-Embedding-0.6B** (Apache-2.0): the
  semantic piece, when needed.
- **MTPLX**: the local server on Apple Silicon.

## The method

Read, try, measure, write. Everything that enters the warehouse passed a test
with real questions: 48 sentences, a held-out quota. The trap test: three cited
answers, two "I don't know". If the model invents, the memory is not ready.

Technology changes fast; the method doesn't.

## The repo

mee-know is at `github.com/mee-ware/mee-know`. The complete guide, with
step-by-step install, the M2 Pro case, local models and zero costs, is in
`docs/TUTORIAL.md`. The warehouse is yours, the engine is replaceable.
