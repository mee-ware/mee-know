# Changelog

Newest first. The versions before 1.9 were a single `bin/mee-know` script; 1.9
is the same product as a package under `src/mee_know/`.

## Unreleased — benchmark of the current code (2027-01-02)

Measured the 42-note anonymised corpus from branch `benchmark-corpus-2027-01`
(122 paraphrased English questions, 20 don't-know traps) on all three
backends with the current code (RRF k=60, chunk embeddings). Full record and
reproduction commands in `benchmarks/RESULTS-2027-01-02.md`.

| backend | top-1 | top-6 | top-40 | clean traps |
| --- | --- | --- | --- | --- |
| `grep` | 85 | 114 | 119 | 0/20 |
| `auto` | 85 | 111 | 120 | 0/20 |
| `semantic` | 85 | 111 | 120 | 0/20 |

Honest reading: RRF + dense fusion did not change top-1 here and slightly
lowered top-6; `auto` and `semantic` are identical by design with a working
endpoint; all 20 traps got a weak result (no relevance floor); the dense
endpoint used for the measurement was the optional, reproducible
`scripts/embedding-lsa.py` (TF-IDF + TruncatedSVD, scikit-learn as a dev-only
dependency), **not Qwen3**, because no Qwen3/Ollama/TEI server was available.
Words-only block: 3631 bytes average, ≈908 tokens at bytes/4, ≈67 ms per call.
README, TUTORIAL and the research report now show these numbers; the 185-note
v1.8 rows and `docs/LAUNCH.md` stay archived historical measurements.

## Unreleased — P1 of the 2027-01-02 research roadmap

Interop, still CLI-first and **no MCP**; no runtime dependency, no new tool
definitions, no new agent hook. Tests in `tests/test_p1.py`.

- **VS Code CLI extension** (`extensions/vscode/`): plain CommonJS, no npm
  dependencies, no build step. Verified against the VS Code docs: chat
  participants are deprecated (18/11/2026) and not supported in the Copilot
  harness, and there is no pre-answer hook API, so the extension runs
  `mee-know context -- "<question>"` via `child_process` (`shell: false`,
  bounded, silent on failure) and opens chat with the block prefilled through
  `workbench.action.chat.open` (`isPartialQuery`). Zero-code fallback assets
  included, documented as less reliable. Opt-in installer flags `--vscode` and
  `--skill` copy the assets (dry-run, backup and `--check` drift detection
  included); they are outside the hook manifest.
- **`mee-know briefing`**: bounded (3000 bytes by default), idempotent section
  between `MEE-KNOW:START/END` markers in `AGENTS.md`, `CLAUDE.md` or
  `.github/copilot-instructions.md`; only the marked section changes.
  `MEE_KNOW_BRIEFING_BYTES` sets the cap.
- **Agent Skill** (`skills/mee-know/SKILL.md`): on-demand instructions for the
  CLI, registered in the extension via `chatSkills` (VS Code 1.109+); a test
  keeps the two copies byte-identical.
- **Obsidian compatibility**: `.obsidian/` and `.trash/` in `SKIP_DIRS`, exact
  `backlinks` in `lint --json`, and `mee-know related <note>` (cached chunk
  vectors or word overlap, never calls the endpoint). `docs/OBSIDIAN.md`
  documents the vault fit; `docs/OBSIDIAN.md` and `extensions/vscode/README.md`
  state the real limits, including the lack of automatic injection in VS Code.

The 185-note / 112-question benchmark stays an archived v1.8 measurement; the
cleaned corpus arrived on `benchmark-corpus-2027-01` and was measured with the
current code (see the benchmark section above), completing item 5 of P0 as a
measurement on a separate branch.

## Unreleased — P0 of the 2027-01-02 research roadmap

CLI-first, no MCP. The context path stays hook/CLI driven; nothing new is
installed, no dependency is added and no tool definitions are added to any
agent. P0 items, each with a test in `tests/test_p0.py` or
`tests/test_p0_eval.py`:

- **OKF v0.2 frontmatter.** `frontmatter.parse_okf` reads `type`, `tags`,
  `status`, `stale_after`, `generated`, `verified` and `sources[]` from a small
  indentation-aware YAML subset; `split()` no longer lets nested keys overwrite
  top-level ones. Lifecycle and trust are honoured (`deprecated`, past
  `stale_after`, human-reviewed > machine-confirmed > unverified). `lint` adds
  informational OKF warnings; old notes are unaffected.
- **OKF catalog and log.** `mee-know okf [--write]` previews or writes the
  reserved `index.md` and an idempotent `log.md` entry. Reserved names are
  never indexed or linted; hooks never generate files.
- **Reciprocal Rank Fusion.** `_fuse` replaces the 8.0/1.5, 3.0/(r+1) and
  20.0/(r+1) magic weights with `weight / (60 + rank)` over BM25, keyword and
  semantic ranked lists.
- **Qwen3 query prefix and chunked embeddings.** Queries get
  `Instruct: ...\nQuery: ...` (`MEE_KNOW_EMBED_QUERY_INSTRUCTION=''` disables);
  documents are embedded bare as bounded overlapping passages instead of
  `body[:6000]`, one vector per chunk in the SQLite `vectors` table, best chunk
  wins. Schema version 4.
- **Shipped eval corpus + don't-know traps.** `tests/fixtures/eval/` (24 notes,
  24 paraphrases, 24 traps), `scripts/eval.py --gate` and
  `tests.test_p0_eval` in CI: 24/24 top-1 and 24/24 clean traps on `grep`.
- **Docs drift.** `docs/TUTORIAL.md` and `CREDITS.md` no longer describe
  `note-vectors.npz`, "v1.0 grep" or Supabase/pgvector as core;
  `docs/LAUNCH.md` is marked as archived launch copy with early-run numbers;
  README distinguishes the shipped regression corpus from the private
  185-note benchmark.

## 1.9 — 2026-12-28

Everything here comes from the two audits run with Arena.ai (v1.7 and v1.8),
plus the defects the second audit found in the v1.8 "fixes". One test per fix;
see `tests/test_v19_engine.py`, `tests/test_v19_sources.py`,
`tests/test_v19_hooks.py` and `tests/test_v19_docs.py`.

### Security

- **No `pickle`.** The word index was unpickled from the state folder, so a
  writable state folder was code execution (a poisoned `word-index.pkl` ran
  `os.system` in the v1.7 code). The index is now SQLite (`index.db`); the saved
  block and the gate are JSON, written through a temporary file and
  `os.replace`. A planted pickle is ignored (it is just a file).
- **The optional Stop hook is out of the default install.** `cattura-note.py`
  sends the last exchange to the Groq API: it now lives in `hooks/optional/`,
  is absent from the installer manifest, has no hidden credential path
  (`GROQ_API_KEY`/`GROQ_KEY_FILE`), refuses to guess `MEE_KNOW_DIR`, and the
  egress is documented in `hooks/README.md` and `SECURITY.md`.
- `scripts/check.sh` looks for API keys and password assignments, not only for
  private paths, and `gitleaks` runs in pre-commit and in CI.

### Fixed

- **Trigger ReDoS.** `trigger:` was compiled as a regex: `(a+)+$` in a note made
  `context` take 21.5 s on 28 characters. Triggers are literal phrases now
  (split on `|`, matched with a substring test), capped at 3 notes, 4,000
  characters per note and 6,000 in total. `lint` warns about regex-shaped
  triggers.
- **BOM and CRLF.** A note saved with a BOM lost its whole frontmatter, so
  `status: superseded` was ignored and the source check was silently disabled.
  Notes are read as `utf-8-sig` and CRLF-normalised.
- **FIFO and special-file sources.** A FIFO listed in `source:` made `context`
  hang until the timeout and `lint` hang for minutes. Sources are `stat`ed
  first; only regular files of at most 32 MB are read; the rest are reported as
  unverifiable, never opened.
- **20 MB hashed five times per message.** Digests are cached on
  `(mtime_ns, size)` in the index and committed at once, so repeating the same
  message costs a `stat` per source, not a read. Five notes following one file
  hash it once.
- **`link` then `lint` said stale.** A relative `source:` was resolved against
  `MEE_KNOW_SOURCE_ROOT` when linking and against the note's folder when
  checking. There is one `resolve_source()`, and `link` records `source_root`
  so the check resolves the same file later.
- **The byte cap cut the wrong end.** Trimming deleted STATUS and RESULTS while
  keeping 12 KB of trigger text, and the hook cut mid-line with no marker. The
  cap is now spent by priority (trigger text, trigger notes, map, status,
  results last, never below one file result), the block says in-band what was
  left out, and the hooks cap at the same byte count on a line boundary.
  A single undroppable trigger note used to fall through to a hard cut: trigger
  text is now shrunk first.
- **`--json` capped the block but not `results[]`.**
- **Prompts that start with a dash.** `context "--json"` and `context "-h"`
  printed argparse help instead of a block; every hook now calls
  `context -- "<prompt>"`, and `context` with no argument reads stdin.
- **Two agents evicted each other's block.** One shared `last-block.json` for
  every session; state is now per session (`MEE_KNOW_SESSION`, default keeps the
  old flat path).
- **The index read each note nine times per message.** One pass, guarded by
  mtime and size.
- **Links could not be resolved unambiguously.** A bare `[[Title]]` matching two
  notes now fails `lint` instead of silently picking one.
- **The installer could not succeed.** It looked for the OpenCode hook one
  directory up after the hooks moved into `v1/` and `v2/`. One manifest in
  `scripts/install.py`, with `--dry-run`, `--check`, `--only`, backups and a
  `--selftest`; `install.sh` and `installa.sh` are wrappers.
- **The gate and the hooks could disagree about the budget.** One constant,
  `MEE_KNOW_MAX_BYTES` (7500), read by the engine and by every adapter.
- **`regenerate`/`_scan` dead code and unused flags removed**; `pagine` and
  `ingest` are documented or optional, not half-wired.

### Added

- `context --explain`: one JSON line on stderr with the decision, terms,
  refresh counters, excluded notes and the number of sources stat'ed and hashed.
- `pyproject.toml` with the `mee-know` entry point (no runtime dependency,
  Python 3.9+), `ruff` configuration, `.pre-commit-config.yaml` (ruff, gitleaks,
  pre-commit-hooks), and a CI matrix (Python 3.9/3.11/3.13 × Linux/macOS/Windows)
  plus a secret-scan job.
- `tests/fixtures/prove.tsv` and `scripts/misura-precisione.py`: the ranking
  numbers in the README can be reproduced on a fresh clone (7/7 top-1 on the
  shipped fixture).
- `tests/test_v19_*.py`: 1 test per defect, including a local `http.server` stub
  for the semantic path (no network, no numpy), a FIFO test, a BOM/CRLF test, a
  poisoned-pickle test and an installer test.
- `docs/CONTRACT.md`: the public contract (the internal `CONTRACT.md` of the
  prototype, rewritten for 1.9). `REVIEW.md` is gone from the tree.

### Changed

- `docs/TUTORIAL.md` and `README.md` describe the 1.9 numbers, files and
  commands; the old ones described `note-vectors.npz`, a 12,000-byte cap and a
  Python 3.10 floor.
- WAL + `busy_timeout` on the index, so several agents' hooks can work at once.

### Windows and macOS

The CI matrix (3.9, 3.11, 3.13 on Linux, macOS and Windows) found four
cross-platform defects, all fixed here: note paths are POSIX everywhere
(`as_posix()`), so `[[booking/x]]` resolves and the state means the same thing
on two systems; areas are split on `/` and no longer vanish on Windows
(`Areas: -`); the Python hooks run the launcher through the interpreter on
Windows, where an extensionless script cannot be exec'd (the JS hooks do the
same through `python`, overridable with `MEE_KNOW_PYTHON`); and `.gitattributes`
keeps the shell scripts at LF, because a CRLF checkout makes them invalid.

## 1.8 — 2026-12-21

- Notes can follow their source (`mee-know link`, `source_hash`), from Flint's
  ideas; the injected block got a byte cap, also from Flint.
- `mee-know conflicts`, `mee-know review`, `mee-know pagine`, `mee-know ingest`.

## 1.7 — 2026-12-19

- Local embedding ranking fused with BM25; `scripts/misura*.py` measurements.
