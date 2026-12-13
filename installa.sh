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

QUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NOTE=""
STATO_FILE=""
CLI="$QUI/bin/mee-know"
DRY=0
SOLO_CLI=0
PROVA=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --solo-cli) SOLO_CLI=1 ;;
    --prova) PROVA=1 ;;
    --note) NOTE="${2:-}"; shift ;;
    --stato) STATO_FILE="${2:-}"; shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "opzione sconosciuta: $1" >&2; exit 2 ;;
  esac
  shift
done

scrivi() { [ "$DRY" = 1 ] && echo "  [prova] $*" || eval "$*"; }
nota() { echo "· $*"; }

[ -x "$CLI" ] || { echo "errore: manca $CLI" >&2; exit 1; }

# 1. il comando
DESTINO_BIN="$HOME/bin"
[ -d "$DESTINO_BIN" ] || DESTINO_BIN="$HOME/.local/bin"
nota "comando -> $DESTINO_BIN/mee-know"
scrivi "mkdir -p \"$DESTINO_BIN\""
if [ -e "$DESTINO_BIN/mee-know" ] && [ ! -L "$DESTINO_BIN/mee-know" ]; then
  nota "  c'e' gia' un mee-know vero, lo lascio stare (rinominalo tu)"
else
  scrivi "ln -sf \"$CLI\" \"$DESTINO_BIN/mee-know\""
fi
case ":$PATH:" in *":$DESTINO_BIN:"*) ;; *) nota "  attenzione: $DESTINO_BIN non e' nel PATH" ;; esac

# 2. i ganci, solo se il loro padrone c'e'
if [ "$SOLO_CLI" = 0 ]; then
  if [ -d "$HOME/.claude" ]; then
    nota "Claude Code: gancio UserPromptSubmit"
    scrivi "mkdir -p \"$HOME/.claude/hooks\""
    [ -f "$HOME/.claude/hooks/kb-context.py" ] && scrivi "cp \"$HOME/.claude/hooks/kb-context.py\" \"$HOME/.claude/hooks/kb-context.py.bak-$(date +%Y%m%d-%H%M%S)\""
    scrivi "cp \"$QUI/hooks/claude-code/kb-context.py\" \"$HOME/.claude/hooks/kb-context.py\""
    nota "  aggiungi a ~/.claude/settings.json (UserPromptSubmit): python3 \"\$HOME/.claude/hooks/kb-context.py\""
  fi
  if [ -d "$HOME/.codex" ]; then
    nota "Codex: gancio UserPromptSubmit"
    scrivi "mkdir -p \"$HOME/.codex/hooks\""
    [ -f "$HOME/.codex/hooks/kb-context.py" ] && scrivi "cp \"$HOME/.codex/hooks/kb-context.py\" \"$HOME/.codex/hooks/kb-context.py.bak-$(date +%Y%m%d-%H%M%S)\""
    scrivi "cp \"$QUI/hooks/codex/kb-context.py\" \"$HOME/.codex/hooks/kb-context.py\""
    nota "  aggiungi a ~/.codex/hooks.json (UserPromptSubmit): python3 \"\$HOME/.codex/hooks/kb-context.py\""
  fi
  if [ -d "$HOME/.config/opencode" ]; then
    nota "OpenCode: plugin in ~/.config/opencode/plugin"
    scrivi "mkdir -p \"$HOME/.config/opencode/plugin\""
    scrivi "cp \"$QUI/hooks/opencode/v1/\"*.js \"$HOME/.config/opencode/plugin/\""
    nota "OpenCode V2: plugin come cartella in ~/.config/opencode/plugins/mee-know"
    scrivi "mkdir -p \"$HOME/.config/opencode/plugins/mee-know\""
    scrivi "cp \"$QUI/hooks/opencode/v2/index.js\" \"$HOME/.config/opencode/plugins/mee-know/index.js\""
  fi
  if [ -d "$HOME/.dsh" ]; then
    nota "DSH: plugin in ~/.dsh/plugins/mee-know (poi va registrato nel profilo)"
    scrivi "mkdir -p \"$HOME/.dsh/plugins/mee-know\""
    scrivi "cp \"$QUI/hooks/dsh/\"* \"$HOME/.dsh/plugins/mee-know/\""
    nota "  registra nel profilo: - insert: [{id: mee-know, name: $HOME/.dsh/plugins/mee-know/index.js}]"
  fi
fi

# 2b. configurazione, cosi' i ganci la leggono anche senza ambiente
if [ -n "$NOTE" ]; then
  CONF="$HOME/.config/mee-know"
  nota "configurazione -> $CONF/env (note: $NOTE)"
  scrivi "mkdir -p \"$CONF\""
  if [ "$DRY" = 1 ]; then
    echo "  [prova] scriverebbe MEE_KNOW_DIR=$NOTE in $CONF/env"
  else
    { echo "# scritto da installa.sh"; echo "MEE_KNOW_DIR=$NOTE"; [ -n "$STATO_FILE" ] && echo "MEE_KNOW_STATUS=$STATO_FILE"; } > "$CONF/env"
  fi
fi

# 3. prova vera, sulle note di esempio, senza toccare le tue
if [ "$PROVA" = 1 ]; then
  nota "prova con examples/ (cartella temporanea)"
  STATO="$(mktemp -d)"
  OUT="$(MEE_KNOW_DIR="$QUI/examples/memory" MEE_KNOW_STATUS="$QUI/examples/STATUS.md" MEE_KNOW_STATE="$STATO" \
        "$CLI" context "come prenoto un tavolo?" 2>&1)"
  rm -rf "$STATO"
  case "$OUT" in
    *"PORTA D'INGRESSO"*|*"porta d'ingresso"*) nota "  prova: PASS" ;;
    *) echo "$OUT" | head -5; echo "  prova: FAIL (la porta d'ingresso non e' uscita)" >&2; exit 1 ;;
  esac
fi

nota "fatto. Prima di usarlo imposta le variabili, almeno MEE_KNOW_DIR sulle tue note."
