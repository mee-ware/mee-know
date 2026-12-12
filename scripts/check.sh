#!/usr/bin/env bash
# check.sh: audit the repository, then run the test suite.
#
# 1. grep for secrets and private absolute paths;
# 2. if anything is found, print the offending lines and exit 1;
# 3. otherwise run the unit tests and exit with their result.
set -u

cd "$(dirname "$0")/.." || exit 1

# What we must never commit:
#   /Users/<name>      a private absolute path (the "..." in docs is not one)
#   sk-...             OpenAI-style API key (only when "sk-" starts a token)
#   ghp_...            GitHub personal access token
#   password=<value>   a plain password (the bare word in prose is fine)
#   api_key=<value>    a plain API key (same: only the assignment counts)
PATTERN='(/Users/[A-Za-z0-9]|(^|[^A-Za-z0-9])sk-[A-Za-z0-9]|ghp_[A-Za-z0-9]|(password|api_key)[[:space:]]*[:=])'

# check.sh contains the patterns themselves: never report the scanner.
# Local state (.local/, .mee-know/) is ignored by git, so it is not audited.
hits=$(grep -rInE -i --binary-files=without-match \
  --exclude-dir=.git \
  --exclude-dir=__pycache__ \
  --exclude-dir=.venv \
  --exclude-dir=node_modules \
  --exclude-dir=.local \
  --exclude-dir=.mee-know \
  --exclude=check.sh \
  "$PATTERN" . 2>/dev/null)

if [ -n "$hits" ]; then
  printf '%s\n' "$hits"
  printf 'check.sh: segreti o percorsi privati trovati (righe sopra)\n' >&2
  exit 1
fi

python3 -m unittest discover -s tests -v
