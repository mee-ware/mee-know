"""Configuration: environment variables, limits, and where state lives.

Every knob is an environment variable, read once at import time. Values are
also read from ``~/.config/mee-know/env`` (``KEY=VALUE``) when it exists, so a
hook launched by an already running app still sees the configuration.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# --- hard limits (documented in README.md, asserted by tests/test_v19_docs) ----

MAP_LIMIT = 20            # door: at most this many notes in the map
MAX_FILE_LINES = 1        # results: matching lines shown per file
MAX_SEARCH_LINES = 20     # search: at most this many lines
LINE_LIMIT = 160          # characters kept per matching line
MAP_TITLE_LIMIT = 100     # characters kept per map title
STATUS_SECTION_CHARS = 350
STATUS_FIRST_SECTION_CHARS = 700

#: Trigger notes are literal phrases, capped three ways, so a single note can
#: never flood the block and no note can make the CLI spin (no regex is run).
TRIGGER_CHARS = 4000      # characters kept per triggered note
MAX_TRIGGER_NOTES = 3     # triggered notes injected in one block
MAX_TRIGGER_TOTAL = 6000  # characters of trigger text in one block
MAX_QUESTION_CHARS = 2000  # question prefix used for matching

#: Bytes of the injected block. Kept below the hooks' own safety cap
#: (hooks read the same variable), so the engine's cut is the one that lands.
DEFAULT_MAX_BYTES = 7500

#: Share of the byte budget per section. The results get the largest share and
#: are trimmed last: a block without results is worse than no block.
BUDGET_SHARE = {"door": 0.28, "status": 0.20, "triggers": 0.16, "results": 0.36}

#: A source file is only hashed when it is a regular file of at most this size.
MAX_SOURCE_BYTES = 32 * 1024 * 1024

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}

RULE = (
    "Rules: don't invent; if the fact isn't here, say so; "
    "cite the file and date; no customer data."
)
DOOR_HEADER = "# mee-know \u2014 entry door"
RESULTS_HEADER = "--- RESULTS ({count} file(s), with path and line) ---"
STATUS_HEADER = "--- STATUS (recent sections of MEE_KNOW_STATUS, with the asked area) ---"
TRIGGER_HEADER = "--- TRIGGER NOTES: the whole note, matched by its trigger ---"


def _env_file() -> Path:
    raw = os.environ.get("MEE_KNOW_ENV_FILE")
    if raw:
        return Path(raw).expanduser()
    return Path.home() / ".config" / "mee-know" / "env"


def _load_env_file(path: Path) -> None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key.startswith("MEE_KNOW_") and not os.environ.get(key):
            os.environ[key] = value


_load_env_file(_env_file())


def env(name: str, default: str = "") -> str:
    value = os.environ.get(name, "").strip()
    return value if value else default


def env_int(name: str, default: int, minimum: int = 0) -> int:
    try:
        return max(minimum, int(env(name, str(default))))
    except ValueError:
        return default


def default_state_dir() -> Path:
    """Per-platform state directory, without adding a dependency."""
    override = env("MEE_KNOW_STATE")
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "mee-know"
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "mee-know"
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg:
        return Path(xdg).expanduser() / "mee-know"
    return Path.home() / ".local" / "state" / "mee-know"


BASE = Path(env("MEE_KNOW_DIR", "./memory")).expanduser()
STATUS_FILE = Path(env("MEE_KNOW_STATUS", "./STATUS.md")).expanduser()
STATE_DIR = default_state_dir()
AREAS = tuple(a.strip() for a in os.environ.get("MEE_KNOW_AREAS", "").split(",") if a.strip())
BACKEND = env("MEE_KNOW_BACKEND", "auto")
SOURCE_ROOT = Path(env("MEE_KNOW_SOURCE_ROOT")).expanduser() if env("MEE_KNOW_SOURCE_ROOT") else None
MAX_AGE_DAYS = env_int("MEE_KNOW_MAX_AGE_DAYS", 7)
MAX_BYTES = env_int("MEE_KNOW_MAX_BYTES", DEFAULT_MAX_BYTES)
MAX_FILES = env_int("MEE_KNOW_RESULT_FILES", 6, minimum=1)
DEBUG = bool(env("MEE_KNOW_DEBUG"))
EMBED_URL = env("MEE_KNOW_EMBED_URL", "http://127.0.0.1:8000/v1/embeddings")
EMBED_MODEL = env("MEE_KNOW_EMBED_MODEL", "text-embedding-qwen3-embedding-0.6b")
EMBED_KEY = env("MEE_KNOW_EMBED_KEY", "mtplx")
#: Seconds. Must stay well below the hooks' timeout: a slow endpoint falls back
#: to words instead of eating the user's turn.
EMBED_TIMEOUT = env_int("MEE_KNOW_EMBED_TIMEOUT_S", 3, minimum=1)


def log_dir() -> Path:
    folder = env("MEE_KNOW_LOG_DIR")
    return Path(folder).expanduser() if folder else BASE / ".mee-log"
