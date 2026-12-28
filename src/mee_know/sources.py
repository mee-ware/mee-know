"""Source files a note follows: resolve, stat, and hash them safely.

The Flint-derived feature ties a note to the file it describes. Getting it wrong
in three ways is easy, so each is handled here and covered by a test:

* **never block**: a FIFO, socket or device in ``source:`` used to hang the CLI
  forever. Only regular files are read, after a ``stat``, with a size cap.
* **one resolver**: ``mee-know link`` and the check run the *same* function, and
  the note records the root it used, so a relative path cannot mean two files.
* **never re-read**: the digest is cached by mtime and size, so a message does
  not hash a 20 MB bundle once per note that follows it.
"""

from __future__ import annotations

import hashlib
import os
import stat as stat_module
import time
from pathlib import Path
from typing import Any, Dict, Optional

from . import config

CHUNK = 1 << 20


def resolve_source(raw: str, meta: Dict[str, str], note: Path) -> Optional[Path]:
    """Where a note's ``source:`` points. Used when writing *and* when reading."""
    raw = (raw or "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    if path.is_absolute():
        return path
    recorded = (meta.get("source_root") or "").strip()
    if recorded:
        return Path(recorded).expanduser() / path
    if config.SOURCE_ROOT is not None:
        return config.SOURCE_ROOT / path
    return note.parent / path


def root_for(raw: str, note: Path) -> str:
    """The root a relative ``source:`` is resolved against, or '' if absolute."""
    path = Path((raw or "").strip()).expanduser()
    if path.is_absolute():
        return ""
    if config.SOURCE_ROOT is not None:
        return str(config.SOURCE_ROOT)
    return ""


def file_state(path: Path) -> Optional[os.stat_result]:
    """stat() with symlinks followed; None when it does not exist."""
    try:
        return os.stat(str(path))
    except OSError:
        return None


def unverifiable_reason(path: Optional[Path]) -> str:
    """Why a source cannot be verified, or '' when it can."""
    if path is None:
        return "no source"
    info = file_state(path)
    if info is None:
        return "missing"
    if not stat_module.S_ISREG(info.st_mode):
        return "not a regular file"
    if info.st_size > config.MAX_SOURCE_BYTES:
        return "too large"
    return ""


def digest(path: Path) -> str:
    """sha256 of a regular file, '' when it cannot be read safely."""
    info = file_state(path)
    if info is None or not stat_module.S_ISREG(info.st_mode):
        return ""
    handle = hashlib.sha256()
    try:
        with open(str(path), "rb") as fh:
            for chunk in iter(lambda: fh.read(CHUNK), b""):
                handle.update(chunk)
    except OSError:
        return ""
    return handle.hexdigest()


class DigestCache:
    """sha256 per source file, reused while mtime_ns and size stay the same.

    Backed by the ``sources`` table of the index, so the cost of a message is
    one ``stat`` per source file instead of a full read. A single run also
    memoises by resolved path, so five notes following one file hash it once.
    """

    def __init__(self, db: Any) -> None:
        self.db = db
        self.memo: Dict[str, str] = {}
        self.hashed = 0        #: files read in this run (tests assert on it)
        self.stats = 0         #: source files stat'ed in this run

    def _stored(self, path: str) -> Optional[Dict[str, Any]]:
        row = self.db.execute(
            "SELECT mtime_ns, size, digest FROM sources WHERE path = ?", (path,)
        ).fetchone()
        return dict(row) if row else None

    def get(self, path: Path) -> str:
        key = str(path)
        if key in self.memo:
            return self.memo[key]
        info = file_state(path)
        self.stats += 1
        if info is None or not stat_module.S_ISREG(info.st_mode):
            self.memo[key] = ""
            return ""
        stored = self._stored(key)
        if stored and stored["mtime_ns"] == info.st_mtime_ns and stored["size"] == info.st_size:
            self.memo[key] = str(stored["digest"])
            return self.memo[key]
        if info.st_size > config.MAX_SOURCE_BYTES:
            self.memo[key] = ""
            return ""
        value = digest(path)
        self.hashed += 1
        self.memo[key] = value
        try:
            self.db.execute(
                "INSERT OR REPLACE INTO sources (path, mtime_ns, size, digest, checked)"
                " VALUES (?, ?, ?, ?, ?)",
                (key, info.st_mtime_ns, info.st_size, value, time.time()),
            )
            # Commit at once: a row that is only in an open transaction is lost
            # when the command exits, and the next message re-reads the file.
            self.db.commit()
        except Exception:
            pass
        return value

    def is_stale(self, meta: Dict[str, str], note: Path) -> bool:
        expected = (meta.get("source_hash") or "").strip().lower()
        source = resolve_source(meta.get("source") or "", meta, note)
        if not expected or source is None:
            return False
        reason = unverifiable_reason(source)
        if reason == "missing":
            return True                     # the file the note describes is gone
        if reason:
            # FIFO, socket, device or a huge file: not readable on the hook path,
            # so it is *not* treated as changed (and lint reports it instead).
            return False
        return self.get(source) != expected
