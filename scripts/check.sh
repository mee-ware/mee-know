#!/usr/bin/env bash
# check.sh: audit the repository, lint it, then run the test suite.
#
# 1. grep for secrets and private absolute paths (edit the PATTERN to widen it);
# 2. if anything is found, print the offending lines and exit 1;
# 3. run ruff when it is installed (CI installs it; nothing is required locally);
# 4. run the unit tests and exit with their result.
#
# With --audit-only it stops after step 3: CI runs the audit and the test
# modules as separate steps, so a red run says which part is red.
#
# Works from any directory, and on Windows through Git Bash: the interpreter is
# `python3` when it exists and `python` when it does not (Windows runners).
set -u

cd "$(dirname "$0")/.." || exit 1

PY="$(command -v python3 || command -v python || echo python)"

# What we must never commit:
#   /Users/<name>, /home/<name>       a private absolute path
#   sk-..., gsk_..., nvapi-...        API keys (OpenAI-style, Groq, NVIDIA)
#   ghp_..., github_pat_...           GitHub tokens
#   password=..., api_key=...         plain assignments
#   GROQ_API_KEY=<value>              the optional Stop hook's key
PATTERN='(/Users/[A-Za-z0-9]|/home/[A-Za-z0-9]|(^|[^A-Za-z0-9])(sk-|gsk_|nvapi-|ghp_|github_pat_)[A-Za-z0-9]|(password|api_key|GROQ_API_KEY)[[:space:]]*[:=][[:space:]]*[^[:space:]"]+)'

# check.sh contains the patterns themselves: never report the scanner. Local
# state lives outside the tree; the optional hook only *mentions* the host name,
# which is documentation, not a credential.
hits=$(grep -rInE -i --binary-files=without-match \
  --exclude-dir=.git \
  --exclude-dir=__pycache__ \
  --exclude-dir=.venv \
  --exclude-dir=node_modules \
  --exclude-dir=.local \
  --exclude-dir=.mee-know \
  --exclude-dir=.selftest \
  --exclude=check.sh \
  "$PATTERN" . 2>/dev/null)

if [ -n "$hits" ]; then
  printf '%s\n' "$hits"
  printf 'check.sh: secrets or private paths found (lines above)\n' >&2
  exit 1
fi

if "$PY" -c "import ruff" >/dev/null 2>&1; then
  printf 'check.sh: ruff\n'
  "$PY" -m ruff check . || exit 1
elif command -v ruff >/dev/null 2>&1; then
  printf 'check.sh: ruff\n'
  ruff check . || exit 1
else
  printf 'check.sh: ruff not installed, skipping the lint step\n'
fi

if [ "${1:-}" = "--audit-only" ]; then
  printf 'check.sh: audit only, tests skipped\n'
  exit 0
fi

"$PY" -m unittest discover -s tests -v
