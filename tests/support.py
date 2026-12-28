"""Shared fixture for the v1.9 tests: a small memory, a status file, an env.

``unittest discover -s tests`` puts this directory on ``sys.path``; the test
modules imported it with ``import support`` and subclasses build their own
notes on top of the four below.

Standard library only. Nothing here touches the network except the one test
that starts a local ``http.server`` stub.
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIN = ROOT / "bin" / "mee-know"
PY = sys.executable

NOTE_BOOKING = """---
name: no-availability
title: Booking with no rows
description: what to show when a booking has no rows
aliases: [empty booking, empty state]
---

# Booking with no rows

When there is nothing, the page says what to do: no rows, one button.
The deposit is shown only when the booking has a date.
"""

NOTE_REFUNDS = """---
name: refunds
title: Refunds
description: how refunds work
aliases: [refund, refunds]
---

# Refunds

A full refund cancels the deposit and sends a notice to the venue.
"""

NOTE_CACHE = """---
name: cache-ttl
title: Cache
description: cache expiry
aliases: [cache, ttl]
---

# Cache

The cache has a five-minute ttl and is invalidated after a save.
"""

NOTE_STATUS = """# Status

## 2026-12-12 - In progress

- Rewriting mee-know v1.9.

## 2026-12-11 - Done

- Green tests on the engine.

## 2026-12-10 - Section three

- OLD-SECTION-THREE must not appear in the context.
"""


class Case(unittest.TestCase):
    """A temporary memory with four notes and an isolated state directory."""

    notes = {
        "booking/no-availability.md": NOTE_BOOKING,
        "booking/refunds.md": NOTE_REFUNDS,
        "general/cache-ttl.md": NOTE_CACHE,
    }
    status_text = NOTE_STATUS

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self._tmp.name)
        self.memory = self.base / "memory"
        self.memory.mkdir()
        for name, text in self.notes.items():
            self.write(name, text)
        self.status = self.base / "STATUS.md"
        self.status.write_text(self.status_text, encoding="utf-8")
        self.state = self.base / "state"
        self.env = dict(os.environ)
        self.env.update(
            MEE_KNOW_DIR=str(self.memory),
            MEE_KNOW_STATUS=str(self.status),
            MEE_KNOW_STATE=str(self.state),
            MEE_KNOW_BACKEND="grep",
            MEE_KNOW_AREAS="booking,general",
            MEE_KNOW_ENV_FILE=str(self.base / "no-env"),
        )
        for key in ("MEE_KNOW_MAX_BYTES", "MEE_KNOW_SESSION", "MEE_KNOW_SOURCE_ROOT",
                    "MEE_KNOW_EMBED_URL", "MEE_KNOW_DEBUG", "MEE_KNOW_RESULT_FILES"):
            self.env.pop(key, None)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # -- helpers -----------------------------------------------------------

    def write(self, name: str, text: str, *, bom: bool = False, crlf: bool = False) -> pathlib.Path:
        path = self.memory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = text
        if crlf:
            data = data.replace("\n", "\r\n")
        raw = ("\ufeff" + data) if bom else data
        path.write_bytes(raw.encode("utf-8"))
        return path

    def run_cli(self, *args: str, timeout: int = 60,
                env_extra: dict | None = None) -> subprocess.CompletedProcess:
        env = dict(self.env)
        if env_extra:
            env.update({key: str(value) for key, value in env_extra.items()})
        return subprocess.run(
            [PY, str(BIN), *args],
            capture_output=True, text=True, encoding="utf-8", env=env,
            timeout=timeout, cwd=str(ROOT),
        )

    def context(self, question: str = "booking deposit", *extra: str, **kwargs):
        return self.run_cli("context", question, *extra, **kwargs)

    def both(self, result: subprocess.CompletedProcess) -> str:
        return (result.stdout or "") + (result.stderr or "")

    def explain(self, result: subprocess.CompletedProcess) -> dict:
        for line in (result.stderr or "").splitlines():
            marker = "mee-know: explain "
            if line.startswith(marker):
                return json.loads(line[len(marker):])
        self.fail("no explain payload on stderr:\n" + self.both(result))

    def state_files(self) -> list[pathlib.Path]:
        if not self.state.exists():
            return []
        return [path for path in self.state.rglob("*") if path.is_file()]
