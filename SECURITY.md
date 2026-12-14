# Security

mee-know reads local markdown files and nothing else. It opens no connections,
sends no telemetry, uploads nothing anywhere.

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

## Before publishing a fork or a memory folder

```bash
bash scripts/check.sh
```

The script searches for private paths, tokens and passwords and runs the test
suite. For an extra check:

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

## Reporting a problem

A security problem is reported privately to the maintainers, not in a public
issue with a live secret inside. If the secret is already public, revoke it
first, then tell the story.
