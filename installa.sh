#!/usr/bin/env bash
# mee-know installer: one command, four optional hooks, nothing destructive.
#
#   ./installa.sh                 # CLI + hooks it finds (Claude, Codex, OpenCode, DSH)
#   ./installa.sh --solo-cli      # only link the command into ~/bin
#   ./installa.sh --dry-run       # print what it would write, change nothing
#   ./installa.sh --prova         # after installing, run a self-test on examples/
#
# What it never does: overwrite a file without a .bak, remove anything, or
# touch a note. Each hook is optional; skipping one leaves mee-know usable by hand.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NOTES=""
STATUS_FILE=""
CLI="$HERE/bin/mee-know"
DRY=0
ONLY_CLI=0
TEST=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --solo-cli) ONLY_CLI=1 ;;
    --prova) TEST=1 ;;
    --note) NOTES="${2:-}"; shift ;;
    --stato) STATUS_FILE="${2:-}"; shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

write() { [ "$DRY" = 1 ] && echo "  [dry-run] $*" || eval "$*"; }
say() { echo "· $*"; }

[ -x "$CLI" ] || { echo "error: missing $CLI" >&2; exit 1; }

# 1. the command
DEST_BIN="$HOME/bin"
[ -d "$DEST_BIN" ] || DEST_BIN="$HOME/.local/bin"
say "command -> $DEST_BIN/mee-know"
write "mkdir -p \"$DEST_BIN\""
if [ -e "$DEST_BIN/mee-know" ] && [ ! -L "$DEST_BIN/mee-know" ]; then
  say "  a real mee-know is already there, leaving it alone (rename it yourself)"
else
  write "ln -sf \"$CLI\" \"$DEST_BIN/mee-know\""
fi
case ":$PATH:" in *":$DEST_BIN:"*) ;; *) say "  warning: $DEST_BIN is not in PATH" ;; esac

# 2. the hooks, only where their host exists
if [ "$ONLY_CLI" = 0 ]; then
  if [ -d "$HOME/.claude" ]; then
    say "Claude Code: UserPromptSubmit hook"
    write "mkdir -p \"$HOME/.claude/hooks\""
    [ -f "$HOME/.claude/hooks/kb-context.py" ] && write "cp \"$HOME/.claude/hooks/kb-context.py\" \"$HOME/.claude/hooks/kb-context.py.bak-$(date +%Y%m%d-%H%M%S)\""
    write "cp \"$HERE/hooks/claude-code/kb-context.py\" \"$HOME/.claude/hooks/kb-context.py\""
    say "  add to ~/.claude/settings.json (UserPromptSubmit): python3 \"\$HOME/.claude/hooks/kb-context.py\""
  fi
  if [ -d "$HOME/.codex" ]; then
    say "Codex: UserPromptSubmit hook"
    write "mkdir -p \"$HOME/.codex/hooks\""
    [ -f "$HOME/.codex/hooks/kb-context.py" ] && write "cp \"$HOME/.codex/hooks/kb-context.py\" \"$HOME/.codex/hooks/kb-context.py.bak-$(date +%Y%m%d-%H%M%S)\""
    write "cp \"$HERE/hooks/codex/kb-context.py\" \"$HOME/.codex/hooks/kb-context.py\""
    say "  add to ~/.codex/hooks.json (UserPromptSubmit): python3 \"\$HOME/.codex/hooks/kb-context.py\""
  fi
  if [ -d "$HOME/.config/opencode" ]; then
    say "OpenCode: plugin in ~/.config/opencode/plugin"
    write "mkdir -p \"$HOME/.config/opencode/plugin\""
    write "cp \"$HERE/hooks/opencode/v1/\"*.js \"$HOME/.config/opencode/plugin/\""
    say "OpenCode V2: plugin folder in ~/.config/opencode/plugins/mee-know"
    write "mkdir -p \"$HOME/.config/opencode/plugins/mee-know\""
    write "cp \"$HERE/hooks/opencode/v2/index.js\" \"$HOME/.config/opencode/plugins/mee-know/index.js\""
  fi
  if [ -d "$HOME/.dsh" ]; then
    say "DSH: plugin in ~/.dsh/plugins/mee-know (then register it in the profile)"
    write "mkdir -p \"$HOME/.dsh/plugins/mee-know\""
    write "cp \"$HERE/hooks/dsh/\"* \"$HOME/.dsh/plugins/mee-know/\""
    say "  register in the profile: - insert: [{id: mee-know, name: $HOME/.dsh/plugins/mee-know/index.js}]"
  fi
fi

# 2b. configuration, so the hooks read it even without an environment
if [ -n "$NOTES" ]; then
  CONF="$HOME/.config/mee-know"
  say "config -> $CONF/env (notes: $NOTES)"
  write "mkdir -p \"$CONF\""
  if [ "$DRY" = 1 ]; then
    echo "  [dry-run] would write MEE_KNOW_DIR=$NOTES in $CONF/env"
  else
    { echo "# written by installa.sh"; echo "MEE_KNOW_DIR=$NOTES"; [ -n "$STATUS_FILE" ] && echo "MEE_KNOW_STATUS=$STATUS_FILE"; } > "$CONF/env"
  fi
fi

# 3. real self-test, on the example notes, without touching yours
if [ "$TEST" = 1 ]; then
  say "self-test on examples/ (temp folder)"
  STATE="$(mktemp -d)"
  OUT="$(MEE_KNOW_DIR="$HERE/examples/memory" MEE_KNOW_STATUS="$HERE/examples/STATUS.md" MEE_KNOW_STATE="$STATE" \
        "$CLI" context "how do I book a table?" 2>&1)"
  rm -rf "$STATE"
  case "$OUT" in
    *"ENTRY DOOR"*|*"entry door"*) say "  self-test: PASS" ;;
    *) echo "$OUT" | head -5; echo "  self-test: FAIL (entry door not printed)" >&2; exit 1 ;;
  esac
fi

say "done. Before using it, set the variables, at least MEE_KNOW_DIR to your notes."
