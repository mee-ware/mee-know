#!/usr/bin/env python3
"""Claude Code UserPromptSubmit hook: put the mee-know block in the context.

Reads the event JSON from stdin, calls ``mee-know context -- "<prompt>"`` and
prints at most ``MEE_KNOW_MAX_BYTES`` bytes (7500 by default, the same budget
the engine uses) as additionalContext. It never blocks and never raises: if
anything goes wrong, the turn continues without the block.

Standard library only. The CLI is found through MEE_KNOW_BIN, then next to
the checkout (../../bin/mee-know), then on PATH.

Install: ~/.claude/hooks/kb-context.py (see hooks/README.md).
"""
import json
import os
import pathlib
import subprocess
import sys

DEFAULT_CAP = 7500
TIMEOUT_SECONDS = 40
MARKER = "... [mee-know: block cut at {cap} bytes (MEE_KNOW_MAX_BYTES)]"


def cap() -> int:
    try:
        value = int(os.environ.get("MEE_KNOW_MAX_BYTES", "") or DEFAULT_CAP)
    except ValueError:
        return DEFAULT_CAP
    return value if value > 0 else 0


def cap_text(text: str) -> str:
    """Same cut as the engine: last whole line plus the marker, never mid-line."""
    limit = cap()
    if not limit or len(text.encode("utf-8")) <= limit:
        return text
    marker = MARKER.format(cap=limit)
    room = limit - len(marker.encode("utf-8")) - 1
    kept = []
    used = 0
    for line in text.split("\n"):
        size = len(line.encode("utf-8")) + 1
        if used + size > room:
            break
        kept.append(line)
        used += size
    return "\n".join(kept) + "\n" + marker


def bin_path() -> str:
    """Where the mee-know CLI lives: env first, then this checkout, then PATH."""
    override = os.environ.get("MEE_KNOW_BIN")
    if override:
        return override
    local = pathlib.Path(__file__).resolve().parents[2] / "bin" / "mee-know"
    return str(local) if local.is_file() else "mee-know"


def command(*args: str) -> list:
    """How to run the CLI: directly where the launcher is executable, through the
    current interpreter on Windows, where an extensionless script is not."""
    exe = bin_path()
    if os.name == "nt" and not exe.lower().endswith(".exe"):
        return [sys.executable, exe, *args]
    return [exe, *args]


def block(prompt: str) -> str:
    """Run ``mee-know context``; an empty string means "no block, carry on".

    ``--`` ends the options: a prompt that starts with a dash ("-f does what?")
    is a question, not a flag, and can never turn into argparse help text.
    """
    result = subprocess.run(
        command("context", "--", prompt),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        return ""
    return (result.stdout or "").strip()


def utf8_stdout() -> None:
    """A Windows console defaults to cp1252: the block would fail to encode."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError, OSError):
        pass


def main() -> int:
    utf8_stdout()
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        prompt = str(event.get("prompt") or "").strip()
        if not prompt:
            return 0
        text = cap_text(block(prompt))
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
