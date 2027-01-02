"""State: the per-session block cache, the gate, and the SQLite index.

Two rules the audit asked for:

* no ``pickle`` and no ``allow_pickle``: the index lives in SQLite, the block in
  JSON, both written with ``os.replace`` so a crash never leaves half a file;
* one cache per session (the default session keeps the historical
  ``last-block.json`` path), so two agents on one machine stop evicting each
  other's block on every message.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

from . import config

SCHEMA_VERSION = "4"


def session_name(raw: Optional[str] = None) -> str:
    value = raw or os.environ.get("MEE_KNOW_SESSION") or "default"
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value))[:120]
    return clean or "default"


def session_dir(session: str) -> Path:
    """The default session keeps the historical flat layout."""
    if session in ("", "default"):
        return config.STATE_DIR
    return config.STATE_DIR / "sessions" / session


def block_path(session: str) -> Path:
    return session_dir(session) / "last-block.json"


def gate_path(session: str) -> Path:
    return session_dir(session) / "gate.json"


def atomic_write_text(path: Path, text: str) -> str:
    """Write through a temp file in the same directory, then rename."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as fh:
                fh.write(text)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
        return ""
    except OSError as exc:
        return str(exc)


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_block(session: str) -> Dict[str, Any]:
    payload = _read_json(block_path(session))
    if payload.get("version") != SCHEMA_VERSION:
        return {}
    return payload


def write_block(session: str, area: str, stamp: float, block: str,
                terms: Optional[list] = None) -> str:
    """The key is ``mtime`` for compatibility with the pre-1.9 state files."""
    payload = {
        "version": SCHEMA_VERSION,
        "area": area,
        "mtime": stamp,
        "block": block,
        "terms": list(terms or []),
        "session": session,
        "saved": time.time(),
    }
    return atomic_write_text(
        block_path(session),
        json.dumps(payload, ensure_ascii=False),
    )


def gate_state(session: str) -> str:
    payload = _read_json(gate_path(session))
    return str(payload.get("status") or "pending")


def set_gate(session: str, status: str) -> str:
    return atomic_write_text(
        gate_path(session),
        json.dumps({"version": SCHEMA_VERSION, "status": status, "at": time.time()}),
    )


# --- SQLite index ------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS notes (
    path TEXT PRIMARY KEY,
    mtime_ns INTEGER,
    size INTEGER,
    title TEXT,
    description TEXT,
    aliases TEXT,
    status TEXT,
    trigger TEXT,
    source TEXT,
    source_hash TEXT,
    source_root TEXT,
    body TEXT,
    body_start INTEGER,
    dl INTEGER,
    head TEXT,
    okf_type TEXT,
    tags TEXT,
    stale_after TEXT,
    generated_by TEXT,
    generated_at TEXT,
    verified_by TEXT,
    trust TEXT,
    okf_sources TEXT
);
CREATE TABLE IF NOT EXISTS postings (
    term TEXT NOT NULL,
    path TEXT NOT NULL,
    tf INTEGER NOT NULL,
    PRIMARY KEY (term, path)
);
CREATE INDEX IF NOT EXISTS postings_term ON postings (term);
CREATE TABLE IF NOT EXISTS sources (
    path TEXT PRIMARY KEY,
    mtime_ns INTEGER,
    size INTEGER,
    digest TEXT,
    checked REAL
);
CREATE TABLE IF NOT EXISTS vectors (
    path TEXT NOT NULL,
    chunk INTEGER NOT NULL,
    dim INTEGER NOT NULL,
    data BLOB NOT NULL,
    PRIMARY KEY (path, chunk)
);
"""


def connect() -> sqlite3.Connection:
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(config.STATE_DIR / "index.db"), timeout=10)
    db.row_factory = sqlite3.Row
    # Several agents (and their hooks) share this file: WAL lets a reader work
    # while another process writes, and the busy timeout absorbs the rest.
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.DatabaseError:
        pass
    try:
        version = db.execute(
            "SELECT value FROM meta WHERE key = 'schema'"
        ).fetchone()
    except sqlite3.DatabaseError:
        version = None
    if version is None or version["value"] != SCHEMA_VERSION:
        for table in ("meta", "notes", "postings", "sources", "vectors"):
            db.execute("DROP TABLE IF EXISTS {}".format(table))
    db.executescript(_SCHEMA)
    db.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('schema', ?)",
        (SCHEMA_VERSION,),
    )
    # Commit the schema work here: a connection that keeps a write transaction
    # open blocks every other agent's hook for the length of its run.
    db.commit()
    return db


def get_meta(db: sqlite3.Connection, key: str, default: str = "") -> str:
    row = db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return str(row["value"]) if row else default


def set_meta(db: sqlite3.Connection, key: str, value: str) -> None:
    db.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, str(value)))
