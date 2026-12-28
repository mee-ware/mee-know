#!/usr/bin/env python3
"""Claude Code PostToolUse hook: after a note is written or edited, look for
similar notes that may contradict it (``mee-know conflicts <file>``).

It never blocks and never raises: if anything goes wrong, the tool result is
left as it was. It only adds the warning as additionalContext so the model can
fix the old note (write the new note first, mark the old one superseded with a
date and a pointer) or drop the warning if there is no contradiction.

Standard library only. The CLI is found through MEE_KNOW_BIN, then next to
the checkout (../../bin/mee-know), then on PATH.

Install: ~/.claude/hooks/controlla-simili.py (see hooks/README.md).
"""
import json
import os
import pathlib
import subprocess
import sys

TIMEOUT_SECONDS = 30
MAX_CHARS = 4000


def bin_path() -> str:
    override = os.environ.get("MEE_KNOW_BIN")
    if override:
        return override
    local = pathlib.Path(__file__).resolve().parents[2] / "bin" / "mee-know"
    return str(local) if local.is_file() else "mee-know"


def utf8_stdout() -> None:
    """A Windows console defaults to cp1252: the block would fail to encode."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError, OSError):
        pass


def command(*args: str) -> list:
    """How to run the CLI: directly where the launcher is executable, through the
    current interpreter on Windows, where an extensionless script is not."""
    exe = bin_path()
    if os.name == "nt" and not exe.lower().endswith(".exe"):
        return [sys.executable, exe, *args]
    return [exe, *args]


def main() -> int:
    utf8_stdout()
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        if str(event.get("tool_name") or "") not in ("Write", "Edit", "MultiEdit", "write", "edit"):
            return 0
        tool_input = event.get("tool_input") or {}
        path = str(tool_input.get("file_path") or tool_input.get("path") or "").strip()
        if not path or not path.endswith(".md"):
            return 0
        if not os.path.isfile(path):
            return 0
        result = subprocess.run(
            command("conflicts", "--", path),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
        text = (result.stdout or "").strip()
        if result.returncode != 0 or not text or "nessuna nota simile" in text:
            return 0
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": "Possibili note in contraddizione (mee-know conflicts):\n" + text[:MAX_CHARS],
            }
        }), flush=True)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
