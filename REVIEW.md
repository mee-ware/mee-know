# REVIEW - publication audit (task-6)

Reviewer: `revisore`. Date: 12/12/2026, 18:40. Repo: `mee-know` (v0.2).
Note: during the audit the files were changed by other agents (README 18:37,
`bin/mee-know` 18:35, CONTRACT/hooks 18:33). This report covers the state seen
at 18:40; if anything changed after that, checks 3 and 4 must be run again
(commands below, one minute).

## Verdict

**Publishable as to content. NOT as to the state of the repo at the time:
2 mechanical blockers before the push** (clone URL, uncommitted worktree).
No secrets, no private paths, no customer data.

## Blockers

1. **Fake clone URL.** `README.md:95` points to
   `https://github.com/your-org/mee-know.git`. The repo has no remote either
   (`git remote -v` empty). The real URL must go in before publishing, otherwise
   the first line of the install does not work.
2. **v0.2 is not committed.** There is only one commit ("Initial mee-know
   scaffold", v0.1). In git: `hooks/`, `scripts/`, `tests/`, `hooks/README.md`
   are untracked; `examples/memory/` is half staged; the deletion of
   `hooks/opencode/mee-know-gate.js` is in the worktree but not staged;
   `bin/mee-know` has unstaged changes. Whoever pushes HEAD publishes v0.1;
   whoever runs `git add -A` also publishes `CONTRACT.md` (see below). Before
   the push: `git add` explicitly the files to publish, commit, verify with
   `git ls-tree -r HEAD --name-only`.

## To decide before publishing (not a blocker: it is in the contract)

- **Reuse does not look at the question.** `context` reuses the block if the
  area and the mtime are the same (`bin/mee-know:455-459`); but the "planned"
  area is either the one named in the question or the last saved one, so in
  practice only the mtime counts. Result: the second question on the same
  subject gets the RESULTS of the previous question. Tested: after `context
  "prenotazioni: booking senza disponibilita"`, the question `context "colori
  contrasto pannello"` answers `{"decisione":"riuso","area":"prenotazioni"}`
  without `results`, with the previous block. README ("Il riuso") and CONTRACT
  say it ("restituisce subito il blocco di prima"), but "Limiti onesti" does
  not warn that the results can belong to another question. With the hooks,
  which call `context` on every message, this is the normal case, not the
  exception. Either say it in the limits, or include the question in the reuse
  key (e.g. a hash of the question).
- **The gate is not opened by `context`.** `context` runs the search but does
  not mark the session "ready": `search` or `mark` are needed
  (`bin/mee-know:509, 537`). Tested: `context` then `gate` exits 2; `search`
  then `gate` exits 0. The OpenCode gate hook was removed (good, see below), so
  today it is not a block; but the README says "a hook can block until the
  agent has searched" and the documented hook never opens the gate. Better to
  say so.

## Minor issues (documentation)

1. `hooks/README.md:28`: "If you copy a hook instead of using the checkout, step
   2 becomes `$HOME/bin/mee-know`" applies to the two Python hooks. For copied
   JS hooks the relative lookup is `~/.config/bin/mee-know` (OpenCode) and
   `~/.dsh/bin/mee-know` (DSH). True only when using `MEE_KNOW_BIN`/`PATH`,
   which is what `install.sh` does.
2. `README.md:11` and `:91`: "no dependency beyond Python 3.10" / "Requires:
   Python 3.10. Nothing else". The OpenCode and DSH hooks are JS and run in the
   agent's Node: no npm package, but a Node runtime is needed. Clarify: "the
   CLI needs only Python; the JS hooks run in the agent's Node". Also the code
   runs on Python 3.9.6 too (here the 8 tests are green on 3.9.6): the stated
   minimum is higher than needed, not a defect.
3. `README.md` command table: `search`, `gate`, `prompt`, `mark`, `status`
   accept `--session` and `gate` also `--tool`, which the README does not
   mention (CONTRACT names `--session` only for `gate`). Optional to document
   them.
4. `CONTRACT.md:56` (internal): "altrimenti tieni l'ultima dello stato"; the
   code now uses the area **with the most results** and the README says so
   (`README.md:68-70`). Align the CONTRACT or it is the only document left
   behind.
5. `README.md` output example: declared "shortened answer", but the result lines
   are not the real ones for the same question (the first real one is
   `design/spazi-e-colori.md:10`, in the example it is
   `prenotazioni/senza-disponibilita.md:9`). If it stays "shortened" it is
   fine; better to regenerate it from a real run so it does not need
   explaining.
6. output example (`README.md:45-65`): the map shows 2 notes out of 5 and the
   STATUS 1 section out of 2 (the code prints 2). Covered by "shortened
   answer", flagged for completeness.
7. `.gitignore` ignores the state only if it sits in `.local/` or `.mee-know/`:
   if a user points `MEE_KNOW_STATE` at the repo root, `dove-siamo.json` stays
   untracked. Nothing else needed (the state is not in the repo).

## Things already in order (verified)

- **Secrets and private paths** - searched in the worktree and in the whole git
  history (`/Users/`, `sk-`, `ghp_`, `password`, `api_key`, `github_pat_`,
  `nvapi-`, `/home/`, email): no secret, no real path, no customer data. The
  only lines containing the patterns are the **texts of the checks themselves**
  (`scripts/check.sh:12-17`, `SECURITY.md:36`, `tests/test_mee_know.py:264`
  which *forbids* `/Users/`, `CONTRACT.md:65` which forbids it, `README.md:17`
  where "token" is prose, `.gitignore:7` `*.secret`,
  `examples/memory/regole/niente-dati-veri.md:12` which forbids them).
- `gitleaks dir . --redact --no-banner` -> `no leaks found`.
- **Clean git history**: one commit (v0.1 scaffold), no secrets.
- **Customer names**: none (also searched `Dall'Oste`, Scicchitano, srwebdemo,
  Le Vigne, Pecora Nera). The examples are invented.
- **the gate is no longer installed by default**: `hooks/opencode/mee-know-gate.js`
  was removed from the worktree and `hooks/README.md` no longer promises it.
  The contradiction "the gate is optional but `install.sh` copies it" is
  closed, provided the deletion is **committed** (it is in HEAD, see blocker 2).

## Checks run (exact result)

### 3. `context` on the examples

Clean state (`MEE_KNOW_STATE` new):

```
MEE_KNOW_DIR=examples/memory MEE_KNOW_STATUS=examples/STATUS.md \
MEE_KNOW_STATE=/tmp/rs4 bin/mee-know context "booking senza disponibilita" --json
```

Result: `decisione: ricerca`, `area: prenotazioni`, `blocco` not empty (2089
characters), `results` 6 lines. Area different from `.`: **OK**. Fields
`decisione`/`area`/`blocco`: **OK** (and `results`).

With `/tmp/review-state` (already populated by a first run, as per the task
command): it prints `{"decisione":"riuso","area":"design"}`. Not a test error:
it is the reuse returning the previous block (see "To decide"). I found no word
of the question naming an area, so the area comes from the results; with the
old state it stays the saved one.

### 4. `bash scripts/check.sh`

```
test_01 ... ok   test_02 ... ok   test_03 ... ok   test_04 ... ok
test_05 ... ok   test_06 ... ok   test_07 ... ok   test_08 ... ok
Ran 8 tests in 0.711s
OK
EXIT=0
```

No secret/path line printed: the grep in the check found nothing. Result:
**GREEN**.

Also tested by hand: Claude Code hook on the example (`echo
'{"prompt":"caparra prenotazione"}' | ... python3 hooks/claude-code/kb-context.py`)
prints a non-empty `hookSpecificOutput.additionalContext`; `context` on an
empty folder exits 0; `status` reads 5 notes and 3 areas.

### 5. README vs code - divergences

No substantial divergence on commands, variables and JSON fields after tonight's
fixes: `context --json` = `{decisione, area, blocco, results}` (README and
CONTRACT agree; on `riuso` there is no `results`, on `errore` there is `error`),
variables and defaults match (`MEE_KNOW_DIR`, `_STATUS`, `_STATE`, `_AREAS`,
`_MAX_AGE_DAYS`, `_BACKEND`, `_BIN`), install copies the four folders named by
the README, the map is max 20, results max 6, status first 2 sections. Only the
"minor" points 1-7 above remain (of which 4 is the CONTRACT, internal).

## Files that must NOT end up in the public repo

- `CONTRACT.md` - internal working contract between the agents (tasks, write
  boundaries). Today it is untracked: do not add it.
- `REVIEW.md` - this report.

## What is missing to close (in order)

1. Put the real repo URL in `README.md:95` (or drop the `git clone` block and
   say "download the zip").
2. Explicit `git add` of bin, hooks, scripts, tests, examples, README, SECURITY,
   CREDITS, LICENSE, .gitignore (NOT CONTRACT.md, NOT REVIEW.md), commit, then
   `git ls-tree` to verify what goes. Include the deletion of
   `hooks/opencode/mee-know-gate.js`.
3. Decide the reuse point (one line in the limits, or a key with the question)
   and align `CONTRACT.md` to the area "with the most results" (even if it
   stays internal).
4. Rerun `bash scripts/check.sh` on the last commit and report the result.
