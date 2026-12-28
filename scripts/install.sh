#!/usr/bin/env bash
# install.sh: thin wrapper around install.py (kept so the documented command
# and older scripts keep working). One installer, an explicit manifest, no eval.
set -u
exec python3 "$(dirname "$0")/install.py" "$@"
