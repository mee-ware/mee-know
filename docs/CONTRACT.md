# mee-know v1.9 — working contract

Product: a proactive knowledge base for coding agents. Markdown on the way in;
before the model answers, mee-know puts the entry door, the status, the trigger
notes and the search results in its context. If the area, the notes and the
question have not changed, the block is reused. No LLM is needed for the search.
The gate is optional.

This file is the contract the code and the tests are held to. It is the public
successor of the internal `CONTRACT.md` of the v0.2 prototype.

## Layout

    bin/mee-know              launcher (inserts src/ on sys.path, calls the CLI)
    src/mee_know/             the package: config, text, frontmatter, state,
                              sources, embed, index, render, engine, lint,
                              extras, cli
    hooks/claude-code/        UserPromptSubmit hook + PostToolUse conflicts hook
    hooks/codex/              the same hook, Codex path
    hooks/opencode/v1,v2/     plugins (JS), two generations
    hooks/dsh/                plugin (JS)
    hooks/optional/           Stop hook that calls the Groq API: NOT installed
    tests/                    unittest, temporary folders, no network
    examples/memory/          fake notes
    examples/STATUS.md        fake status
    scripts/install.py        the installer: one manifest, backups, --check
    scripts/check.sh          secret scan + ruff + the test suite
    scripts/misura*.py        measurement: size and ranking

## Configuration (environment variables)

    MEE_KNOW_DIR=./memory
    MEE_KNOW_STATUS=./STATUS.md              (optional)
    MEE_KNOW_STATE=<platform state dir>      (Linux: $XDG_STATE_HOME/mee-know)
    MEE_KNOW_ENV_FILE=~/.config/mee-know/env
    MEE_KNOW_SESSION=default                 (one block per session)
    MEE_KNOW_AREAS=                          (comma-separated; default: subfolders)
    MEE_KNOW_MAX_AGE_DAYS=7                  (0 disables the reuse age check)
    MEE_KNOW_MAX_BYTES=7500                  (0 disables the cap)
    MEE_KNOW_RESULT_FILES=6
    MEE_KNOW_SOURCE_ROOT=
    MEE_KNOW_BACKEND=auto                    (auto | grep | semantic)
    MEE_KNOW_EMBED_URL=http://127.0.0.1:8000/v1/embeddings
    MEE_KNOW_EMBED_MODEL=text-embedding-qwen3-embedding-0.6b
    MEE_KNOW_EMBED_TIMEOUT_S=3
    MEE_KNOW_DEBUG=

## Commands

    mee-know context ["<question>"] [--json] [--explain] [--session S]
      prints: entry door + STATUS + trigger notes + results (max 6 files)
      reads the question from stdin when the argument is missing
      saves {area, mtime, block, terms} in
        STATE/sessions/<session>/last-block.json   (default session: STATE/last-block.json)
      reuses it if the area, the notes' stamp and the question's words match;
      otherwise searches
      never blocks; always exits 0, even on an empty folder or a broken note

    mee-know search "<query>"       max 20 lines, opens the gate
    mee-know gate [--session S]     exits 2 if no search has run (optional)
    mee-know prompt | mark | status
    mee-know lint [--json]          exits 1 on the errors listed below
    mee-know review [--ok] | conflicts [FILE...] [--all] | pagine [AREA] | log
    mee-know link NOTE SOURCE       writes source, source_hash, source_root
    mee-know ingest FILE            optional, needs MEE_KNOW_CHAT_URL

## Format of `context` (generated door, not a file)

    # mee-know — entry door
    Rules: don't invent; if the fact isn't here, say so; cite the file and date; no customer data.
    Areas: booking, auth, payments
    Map:
    - booking-empty-state.md · Booking widget empty state — ...
    Area: booking. Searched: 12/12 18:05.

    --- STATUS (recent sections of MEE_KNOW_STATUS, with the asked area) ---

    --- TRIGGER NOTES: the whole note, matched by its trigger ---

    --- RESULTS (N file(s), with path and line) ---

- The map lists up to 20 notes: `filename · title — description` from the
  frontmatter.
- The area comes from `MEE_KNOW_AREAS` or the subfolders; a named area in the
  question wins, then the area with the most results, then the last one used,
  then `general`.
- If there is no status, the STATUS block is omitted.
- Trigger notes are matched **literally** (phrases split on `|`), capped at 3
  notes, 4,000 characters each and 6,000 characters in total.
- `--json`: `{"decision": "search"|"reuse"|"error", "area": "...", "block": "...",
  "results": [{"path", "line", "text"}]}` — the block is capped exactly as the
  plain output is.
- `--explain`: one JSON line on stderr with the decision, the terms, the refresh
  counters, the notes excluded as superseded or stale, and how many sources were
  stat'ed and hashed.

## Byte cap

The block is at most `MEE_KNOW_MAX_BYTES` UTF-8 bytes. Over the cap, sections are
trimmed by priority — trigger text, trigger notes, map lines, status, results
(results last, never below one file) — and the block carries an in-band notice of
what was left out plus a marker line. The hooks cap their own output at the same
number on a line boundary.

## Guarantees

- No LLM and no network by default. The only egress in the repository is the
  optional Stop hook in `hooks/optional/`, which calls the Groq API.
- No `pickle`: the index is SQLite (`index.db`), the saved block and the gate are
  JSON, written through a temporary file and `os.replace`.
- A note is read at most once per run, and not at all while its mtime and size
  are unchanged.
- A source file is `stat`ed before it is read; a FIFO, device, directory or a
  file over 32 MB is unverifiable, never opened.
- `source:` is resolved by one function, used both when `link` writes the hash
  and when the check compares it; a relative source records `source_root`.
- `lint` exits 1 on broken links, ambiguous links (a bare `[[Title]]` that
  matches two notes), missing name/title or description, duplicate names, and
  stale sources. Orphan notes, unverifiable sources and regex-shaped triggers are
  warnings.
- Every hook exits 0 and prints nothing when the CLI fails.
- No secrets, no absolute paths like `/Users/...`, no customer data in the repo.
  The examples are fake.
