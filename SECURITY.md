# Security

mee-know reads local markdown files. With one explicitly opt-in exception (see
"Egress" below) it opens no connections, sends no telemetry and uploads nothing
anywhere.

## Egress: the one component that leaves the machine

`hooks/optional/cattura-note.py` is a Stop hook that turns a finished exchange
into notes. To decide whether there is anything worth keeping it sends the last
user message and the last assistant reply to the **Groq API**
(`https://api.groq.com`, model `openai/gpt-oss-120b`).

- It is **not** installed by `scripts/install.py` and it is not part of any
  manifest: you copy it yourself, only if you accept the egress.
- It keeps no credential in the source: `GROQ_API_KEY` or `GROQ_KEY_FILE`
  (default `~/.config/mee-know/groq.key`) must be set, and `MEE_KNOW_DIR` must be
  set — it refuses to guess where the notes live.
- It never blocks and never raises: if anything fails the turn ends as it would
  have.

Everything else stays local: the embedding endpoint defaults to
`http://127.0.0.1:8000`, and `mee-know ingest` does nothing until
`MEE_KNOW_CHAT_URL` is set. Pointing either variable at a remote server is your
choice, and it is the only way the CLI itself can leave the machine.

## What must never go into the memory

Notes enter the model's context, so they end up in session logs and, very often,
in the repository.

- No keys, tokens or passwords, not even expired ones.
- No paths of the machine you work on (`/Users/...`, `/home/...`).
- No real customer names, emails, addresses or phone numbers: fake data only in
  examples.
- No private or internal URLs.

If a note needs a real value, write the rule without the value: the value lives
in the system, not in the note.

## Local state

`MEE_KNOW_STATE` holds `index.db` (SQLite: note paths, words, digests, vectors),
`sessions/<name>/last-block.json` and `gate.json`. It is plain data, never code:
nothing in the state directory is executed or unpickled, so a state folder you
did not create cannot run anything (v1.8 kept a `pickle` file there; v1.9 does
not). Deleting the folder is always safe — it is rebuilt from the notes.

Paths in the state are the paths of your machine, so treat the folder as private
and do not commit it.

## Before publishing a fork or a memory folder

```bash
bash scripts/check.sh
```

The script searches for private paths, API keys and password assignments, runs
`ruff` when it is installed, and then the test suite. For an extra check:

```bash
gitleaks dir . --redact --no-banner
```

Manual search for private paths only:

```bash
rg -n "/Users/|/home/|[\w.+-]+@[\w-]+\.[A-Za-z]{2,}|nvapi-|sk-[A-Za-z0-9]|ghp_|github_pat_" .
```

A clean working tree is not enough: if an old commit contains a secret, the
secret is still in the history. In that case start from a new repository or
rewrite the history before publishing.

`.pre-commit-config.yaml` runs `gitleaks` (needs the binary on `PATH`) and
`ruff` on every commit if you run `pre-commit install`. CI runs `scripts/check.sh`
- the repository's own key and path scan plus the test suite - on Python 3.9,
3.11 and 3.13 for Linux, macOS and Windows.

## Reporting a problem

A security problem is reported privately to the maintainers, not in a public
issue with a live secret inside. If the secret is already public, revoke it
first, then tell the story.
