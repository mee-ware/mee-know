# mee-know v0.2 - working contract

Product: a proactive knowledge base for coding agents. Markdown on the way in;
before the model answers, mee-know puts the entry door, the status and the
search results in its context. If the area and the base have not changed, the
block is reused. No LLM for the search. The gate is optional.

## Layout

    bin/mee-know            CLI, Python 3.10+, standard library only
    hooks/claude-code/      UserPromptSubmit hook (Python)
    hooks/codex/            same hook, Codex path
    hooks/opencode/         plugin (JS)
    hooks/dsh/              plugin (JS)
    tests/                  unittest, temporary folders, no network
    examples/memory/        5 fake notes
    examples/STATUS.md      fake status
    scripts/install.sh      copies the hooks to the right places, with backups
    scripts/check.sh        audit: no secrets / private paths; runs the tests

## Configuration (environment variables)

    MEE_KNOW_DIR=./memory
    MEE_KNOW_STATUS=./STATUS.md          (optional)
    MEE_KNOW_STATE=~/.local/state/mee-know
    MEE_KNOW_AREAS=                      (comma-separated list; default: subfolders)
    MEE_KNOW_MAX_AGE_DAYS=7
    MEE_KNOW_BACKEND=auto                (default: BM25 words + local Qwen embeddings when the endpoint answers)

## Commands

    mee-know context "<question>" [--json]
      prints: entry door + first 2 sections of STATUS + grep results (max 6 files)
      saves {area, mtime, block} in STATE/dove-siamo.json
      reuses it if area and folder mtime are the same; otherwise searches
      never blocks; always exits 0

    mee-know search "<query>"
    mee-know gate [--session S]     exits 2 if no search has run (optional)
    mee-know prompt | mark | status

## Format of `context` (generated door, not a file)

    # mee-know - entry door
    Rules: do not invent; if the fact is not here, say so; cite the file and the date; no customer data.
    Areas: booking, auth, payments
    Map: booking-empty-state.md · Booking widget empty state - ...
    Area: booking. Consulted: 12/12 18:05.

    --- STATUS (first 2 sections of MEE_KNOW_STATUS) ---

    --- RESULTS (up to 6 files, with path and line) ---

- The map lists up to 20 notes: `filename · title — description` from the frontmatter.
- Area from MEE_KNOW_AREAS or from the subfolders; if the question names an area, use that; otherwise keep the last one from the state.
- If there is no status, the STATUS line is omitted.

- `--json`: {"decision": "search"|"reuse"|"error", "area": "...", "block": "...", "results": [...]}
- `MEE_KNOW_MAX_AGE_DAYS`: a saved block older than N days is searched again (0 = never).

## Rules

- No LLM, no network by default.
- No secrets, no absolute paths like /Users/..., no customer data in the repo.
- The examples are fake.
- The gate is optional: the default is `context`, which does not block.
- The hooks are thin: they call `bin/mee-know context`.

## Write boundaries (one agent per folder)

- bin/            -> engine
- hooks/          -> hooks
- tests/          -> tests
- README.md, examples/, CREDITS.md, SECURITY.md -> documents
- scripts/, .gitignore -> packaging
- REVIEW.md (report only) -> reviewer
