#!/usr/bin/env bash
# install.sh: copy the four mee-know hooks where each agent looks for them.
#
#   hooks/claude-code/  -> $HOME/.claude/hooks/
#   hooks/codex/        -> $HOME/.codex/hooks/
#   hooks/opencode/     -> $HOME/.config/opencode/plugin/
#   hooks/dsh/          -> $HOME/.dsh/plugins/mee-know/
#
# An existing file is never overwritten without a copy: the old one is saved
# as <file>.bak-<date>. If the source is already identical, nothing is touched.
# If the repository is incomplete, nothing is touched at all.
set -u

repo="$(cd "$(dirname "$0")/.." && pwd)"
today="$(date +%Y%m%d)"
home="${HOME:?install.sh: HOME non impostata}"

# The four hook folders, relative to the repository root.
hook_dirs="hooks/claude-code hooks/codex hooks/opencode hooks/dsh"

# 1. Completeness check: no half-install, ever.
# A hook folder must exist, and must contain at least one code file
# (a README or a dotfile is not a hook).
is_hook_file() {
  case "$(basename "$1")" in
    *.md | .*) return 1 ;;
  esac
  return 0
}

incomplete=0
if [ ! -f "$repo/bin/mee-know" ]; then
  echo "install.sh: missing bin/mee-know" >&2
  incomplete=1
fi
for d in $hook_dirs; do
  found=0
  for f in "$repo/$d"/*; do
    [ -f "$f" ] && is_hook_file "$f" && found=1
  done
  if [ "$found" -eq 0 ]; then
    echo "install.sh: missing $d/ (or no hook files)" >&2
    incomplete=1
  fi
done
if [ "$incomplete" -ne 0 ]; then
  echo "install.sh: incomplete repo, touching nothing." >&2
  exit 1
fi

# 2. Copy one file, backing up the previous version unless it is identical.
install_file() {
  src="$1"
  dest="$2"
  if [ -e "$dest" ] && cmp -s "$src" "$dest"; then
    echo "identico:  $dest"
    return 0
  fi
  if [ -e "$dest" ]; then
    bak="$dest.bak-$today"
    [ -e "$bak" ] && bak="$bak-$$"
    if ! cp -p "$dest" "$bak"; then
      echo "install.sh: backup failed, not touching $dest" >&2
      return 1
    fi
    echo "backup:    $bak"
  fi
  mkdir -p "$(dirname "$dest")" || return 1
  if cp -p "$src" "$dest"; then
    echo "installato: $dest"
  else
    echo "install.sh: copy failed: $dest" >&2
    return 1
  fi
}

# 3. Copy every code file of a hook folder (README and dotfiles stay home).
copy_hooks() {
  src_dir="$1"
  dest_dir="$2"
  copied=0
  for src in "$src_dir"/*; do
    [ -f "$src" ] || continue
    is_hook_file "$src" || continue
    install_file "$src" "$dest_dir/$(basename "$src")" || return 1
    copied=$((copied + 1))
  done
  [ "$copied" -gt 0 ]
}

copy_hooks "$repo/hooks/claude-code" "$home/.claude/hooks" || exit 1
copy_hooks "$repo/hooks/codex" "$home/.codex/hooks" || exit 1
copy_hooks "$repo/hooks/opencode" "$home/.config/opencode/plugin" || exit 1
copy_hooks "$repo/hooks/dsh" "$home/.dsh/plugins/mee-know" || exit 1

# 4. What the agent still needs from a human.
cat <<EOF

Done. Now the hooks must be able to find mee-know.

  1. Put the CLI on the PATH (once, in your ~/.zprofile or similar):
       export PATH="$repo/bin:\$PATH"
     or, if you prefer not to touch PATH, set MEE_KNOW_BIN:
       export MEE_KNOW_BIN="$repo/bin/mee-know"

  2. Configure the base (the variables are those in README.md):
       MEE_KNOW_DIR=./memory
       MEE_KNOW_STATUS=./STATUS.md
       MEE_KNOW_STATE=\$HOME/.local/state/mee-know
       MEE_KNOW_AREAS=
       MEE_KNOW_MAX_AGE_DAYS=7

  3. Open a new agent session: hooks load at startup.
     Claude Code and Codex must also be registered on the UserPromptSubmit event
     (~/.claude/settings.json and ~/.codex/hooks.json): the ready JSON is in
     "$repo/hooks/README.md".

  4. Check everything before using it:
       bash "$repo/scripts/check.sh"

Old files are safe next to the new ones, as <file>.bak-$today.
EOF
