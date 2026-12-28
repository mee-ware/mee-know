#!/usr/bin/env bash
# installa.sh: one command, the hooks of every agent it finds, nothing destructive.
#
#   ./installa.sh                 # CLI + hooks it finds (Claude, Codex, OpenCode, DSH)
#   ./installa.sh --solo-cli      # only link the command
#   ./installa.sh --dry-run       # print what it would write, change nothing
#   ./installa.sh --prova         # self-test on examples/ after installing
#
# A thin, flag-compatible wrapper around scripts/install.py: the manifest
# lives there, and the Stop hook that talks to Groq is deliberately not part
# of it.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run)   ARGS+=("--dry-run") ;;
    --solo-cli)  ARGS+=("--only-cli") ;;
    --prova)     ARGS+=("--selftest") ;;
    --note)      ARGS+=("--notes" "${2:-}"); shift ;;
    --stato)     ARGS+=("--status" "${2:-}"); shift ;;
    -h|--help)   sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

exec python3 "$HERE/scripts/install.py" "${ARGS[@]}"
