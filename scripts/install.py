#!/usr/bin/env python3
"""Install the mee-know hooks, and only the hooks that belong to each agent.

One installer, an explicit manifest, no half-installs, no ``eval``. The old
bash version could not succeed once the OpenCode hooks moved into ``v1/`` and
``v2/`` folders (it looked for hook *files* one level up), and the two scripts
in the repository disagreed about what to copy.

Usage:

    python3 scripts/install.py                 # copy the hooks it finds a host for
    python3 scripts/install.py --dry-run       # print what it would write
    python3 scripts/install.py --check         # compare installed files, exit 1 if different
    python3 scripts/install.py --only-cli      # link the command only
    python3 scripts/install.py --skill         # Agent Skill for VS Code Copilot
    python3 scripts/install.py --vscode        # VS Code CLI extension (no MCP)
    python3 scripts/install.py --root DIR      # install under DIR instead of $HOME
    python3 scripts/install.py --selftest      # run the CLI on examples/

The Stop hook that sends an exchange to Groq lives in ``hooks/optional`` and is
deliberately absent from the manifest: nothing in this installer moves private
conversation text off the machine.
"""

from __future__ import annotations

import argparse
import filecmp
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

REPO = Path(__file__).resolve().parents[1]

#: host -> (marker directory that means "this agent is installed", files)
MANIFEST: Dict[str, Tuple[str, List[Tuple[str, str]]]] = {
    "claude-code": (
        ".claude",
        [
            ("hooks/claude-code/kb-context.py", ".claude/hooks/kb-context.py"),
            ("hooks/claude-code/controlla-simili.py", ".claude/hooks/controlla-simili.py"),
        ],
    ),
    "codex": (
        ".codex",
        [("hooks/codex/kb-context.py", ".codex/hooks/kb-context.py")],
    ),
    "opencode-v1": (
        ".config/opencode",
        [("hooks/opencode/v1/mee-know-context.js", ".config/opencode/plugin/mee-know-context.js")],
    ),
    "opencode-v2": (
        ".config/opencode",
        [("hooks/opencode/v2/index.js", ".config/opencode/plugins/mee-know/index.js")],
    ),
    "dsh": (
        ".dsh",
        [("hooks/dsh/index.js", ".dsh/plugins/mee-know/index.js")],
    ),
}

#: Opt-in, CLI-first extras for VS Code. Not in MANIFEST: they are not hooks,
#: and no agent folder is required for them to make sense.
SKILL_FILES = [("skills/mee-know/SKILL.md", ".copilot/skills/mee-know/SKILL.md")]
VSCODE_DEST = ".vscode/extensions/mee-ware.mee-know-0.1.0"
VSCODE_FILES = [
    "package.json", "extension.js", "README.md",
    "skills/mee-know/SKILL.md",
    "examples/copilot-instructions.md", "examples/tasks.json",
]

HINTS = """
Next steps
  1. Put the command on PATH, or point the hooks at it:
       export PATH="{repo}/bin:$PATH"
       # or
       export MEE_KNOW_BIN="{repo}/bin/mee-know"
  2. Configure the base (all variables are in README.md):
       MEE_KNOW_DIR=./memory
       MEE_KNOW_STATUS=./STATUS.md
  3. Register the hooks you want:
       Claude Code  ~/.claude/settings.json       (hooks/README.md, UserPromptSubmit)
       Codex        ~/.codex/hooks.json           (hooks/README.md, UserPromptSubmit)
       OpenCode     nothing to register, it loads plugins at startup
       DSH          add the plugin folder to the profile
  4. Verify:  bash {repo}/scripts/check.sh
"""


def missing_sources() -> List[str]:
    missing = []
    if not (REPO / "bin" / "mee-know").is_file():
        missing.append("bin/mee-know")
    for _host, (marker, files) in MANIFEST.items():
        if not (REPO / marker).exists():          # host not installed here
            continue
        for source, _dest in files:
            if not (REPO / source).is_file():
                missing.append(source)
    return missing


def copy_one(source: Path, dest: Path, dry: bool, backup: bool = True) -> str:
    """Copy unless identical; back up what is already there."""
    if dest.exists() and filecmp.cmp(str(source), str(dest), shallow=False):
        return "identical: {}".format(dest)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if dest.exists() and backup:
        target = dest.with_name("{}.bak-{}".format(dest.name, stamp))
        if dry:
            return "[dry-run] backup {} -> {}".format(dest, target)
        shutil.copy2(str(dest), str(target))
    if dry:
        return "[dry-run] copy {} -> {}".format(source, dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(source), str(dest))
    return "installed: {}".format(dest)


def install(root: Path, dry: bool, only: List[str]) -> int:
    missing = missing_sources()
    if missing:
        print("install: incomplete repository, touching nothing: {}".format(", ".join(missing)),
              file=sys.stderr)
        return 1
    written = 0
    for host, (marker, files) in MANIFEST.items():
        if only and host not in only:
            continue
        if not (root / marker).exists():
            print("skip {}: no {}/ in {}".format(host, marker, root))
            continue
        for source, dest in files:
            print(copy_one(REPO / source, root / dest, dry))
            written += 1
    if not written:
        print("nothing to do: no agent folder found under {}".format(root))
    return 0


def extras_files(skill: bool, vscode: bool) -> List[Tuple[str, str]]:
    """Sources and destinations of the opt-in VS Code / skill assets."""
    out: List[Tuple[str, str]] = []
    if skill:
        out.extend(SKILL_FILES)
    if vscode:
        out.extend(("extensions/vscode/" + name, VSCODE_DEST + "/" + name)
                   for name in VSCODE_FILES)
    return out


def install_extras(root: Path, dry: bool, skill: bool, vscode: bool) -> int:
    files = extras_files(skill, vscode)
    missing = [str(REPO / source) for source, _dest in files if not (REPO / source).is_file()]
    if missing:
        print("install: missing extras, touching none: {}".format(", ".join(missing)),
              file=sys.stderr)
        return 1
    for source, dest in files:
        print(copy_one(REPO / source, root / dest, dry))
    return 0


def check(root: Path) -> int:
    problems = 0
    # Extras are opt-in: check only the ones that are actually installed.
    for source, dest in extras_files(True, True):
        target = root / dest
        if target.exists() and not filecmp.cmp(str(REPO / source), str(target), shallow=False):
            print("different: {}".format(target))
            problems += 1
    for _host, (marker, files) in MANIFEST.items():
        if not (root / marker).exists():
            continue
        for source, dest in files:
            target = root / dest
            if not target.exists():
                print("missing:   {}".format(target))
                problems += 1
            elif not filecmp.cmp(str(REPO / source), str(target), shallow=False):
                print("different: {}".format(target))
                problems += 1
            else:
                print("ok:        {}".format(target))
    return 1 if problems else 0


def link_cli(root: Path, dry: bool) -> int:
    repo_cli = REPO / "bin" / "mee-know"
    if not repo_cli.is_file():
        print("install: missing bin/mee-know", file=sys.stderr)
        return 1
    candidates = [root / "bin", root / ".local" / "bin"]
    target_dir = next((path for path in candidates if path.is_dir()), candidates[0])
    target = target_dir / "mee-know"
    if target.exists() and not target.is_symlink():
        print("a real mee-know is already there, leaving it alone: {}".format(target))
        return 0
    if dry:
        print("[dry-run] link {} -> {}".format(repo_cli, target))
        return 0
    target_dir.mkdir(parents=True, exist_ok=True)
    try:
        if target.is_symlink() or target.exists():
            target.unlink()
        target.symlink_to(repo_cli)
    except OSError as exc:
        print("install: cannot link the CLI ({}); use MEE_KNOW_BIN instead".format(exc))
        return 0
    print("installed: {}".format(target))
    return 0


def selftest() -> int:
    workdir = REPO / ".selftest"
    env = dict(os.environ)
    env.update({
        "MEE_KNOW_DIR": str(REPO / "examples" / "memory"),
        "MEE_KNOW_STATUS": str(REPO / "examples" / "STATUS.md"),
        "MEE_KNOW_STATE": str(workdir),
        "MEE_KNOW_BACKEND": "grep",
    })
    result = subprocess.run(
        [sys.executable, str(REPO / "bin" / "mee-know"), "context", "how do I book a table?"],
        capture_output=True, text=True, env=env,
    )
    shutil.rmtree(str(workdir), ignore_errors=True)
    if result.returncode != 0 or "entry door" not in result.stdout.lower():
        print("self-test: FAIL")
        print((result.stdout or "")[:500])
        return 1
    print("self-test: PASS ({} bytes of block)".format(len(result.stdout.encode("utf-8"))))
    return 0


def write_config(root: Path, notes: str, status: str) -> None:
    config_dir = root / ".config" / "mee-know"
    config_dir.mkdir(parents=True, exist_ok=True)
    lines = ["# written by install.py", "MEE_KNOW_DIR={}".format(notes)]
    if status:
        lines.append("MEE_KNOW_STATUS={}".format(status))
    (config_dir / "env").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("config -> {}".format(config_dir / "env"))


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install the mee-know hooks, safely.")
    parser.add_argument("--dry-run", action="store_true", help="print, do not write")
    parser.add_argument("--check", action="store_true", help="compare installed files")
    parser.add_argument("--only", action="append", default=[],
                        choices=sorted(MANIFEST), help="install one host only")
    parser.add_argument("--only-cli", action="store_true", help="link the command only")
    parser.add_argument("--no-cli", action="store_true", help="skip linking the command")
    parser.add_argument("--root", default=None, help="install under this folder instead of $HOME")
    parser.add_argument("--notes", default=None, help="write MEE_KNOW_DIR into the config")
    parser.add_argument("--status", default=None, help="write MEE_KNOW_STATUS into the config")
    parser.add_argument("--skill", action="store_true",
                        help="install the Agent Skill into ~/.copilot/skills/ (VS Code, CLI-first)")
    parser.add_argument("--vscode", action="store_true",
                        help="install the VS Code CLI extension into ~/.vscode/extensions/")
    parser.add_argument("--selftest", action="store_true",
                        help="after installing, run the CLI on examples/")
    args = parser.parse_args(argv)

    root = Path(args.root).expanduser() if args.root else Path.home()
    if args.check:
        return check(root)
    status = 0
    if not args.no_cli:
        status |= link_cli(root, args.dry_run)
    if not args.only_cli:
        status |= install(root, args.dry_run, args.only)
    if args.skill or args.vscode:
        status |= install_extras(root, args.dry_run, args.skill, args.vscode)
    if args.notes:
        write_config(root, args.notes, args.status or "")
    if not args.dry_run:
        print(HINTS.format(repo=REPO))
    if args.selftest and not args.dry_run:
        status |= selftest()
    return status


if __name__ == "__main__":
    raise SystemExit(main())
