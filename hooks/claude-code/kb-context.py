#!/usr/bin/env python3
"""Claude Code UserPromptSubmit hook: put the mee-know block in the context.

Reads the event JSON from stdin, calls `mee-know context "<prompt>"` and
prints at most 8000 characters as additionalContext. It never blocks and
never raises: if anything goes wrong, the turn continues without the block.

Standard library only. The CLI is found through MEE_KNOW_BIN, then next to
the checkout (../../bin/mee-know), then on PATH.

Install: ~/.claude/hooks/kb-context.py (see hooks/README.md).
"""
import json
import os
import pathlib
import subprocess
import sys

MAX_CHARS = 8000
TIMEOUT_SECONDS = 40


def bin_path() -> str:
    """Where the mee-know CLI lives: env first, then this checkout, then PATH."""
    override = os.environ.get("MEE_KNOW_BIN")
    if override:
        return override
    local = pathlib.Path(__file__).resolve().parents[2] / "bin" / "mee-know"
    return str(local) if local.is_file() else "mee-know"


def block(prompt: str) -> str:
    """Run `mee-know context`; an empty string means "no block, carry on"."""
    result = subprocess.run(
        [bin_path(), "context", prompt],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        return ""
    return (result.stdout or "").strip()


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        prompt = str(event.get("prompt") or "").strip()
        if not prompt:
            return 0
        text = block(prompt)[:MAX_CHARS]
        if text:
            print(
                json.dumps(
                    {
                        "hookSpecificOutput": {
                            "hookEventName": "UserPromptSubmit",
                            "additionalContext": text,
                        }
                    }
                ),
                flush=True,
            )
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
