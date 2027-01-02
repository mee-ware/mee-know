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

#: Reciprocal Rank Fusion (Cormack, Clarke & Buttcher 2009): each ranked
#: list contributes ``weight / (k + rank)`` with 1-based ranks, so scores
#: never need calibration between unbounded BM25 and narrow-band cosine.
#: Equal weights until the shipped eval corpus says otherwise.
RRF_K = 60
RRF_WEIGHT_BM25 = 1.0
RRF_WEIGHT_KEYWORD = 1.0
RRF_WEIGHT_SEMANTIC = 1.0
RRF_POOL = 50  # candidates taken from each list before fusion

#: OKF v0.2 trust tiers (SPEC §5.3): human-reviewed notes outrank
#: machine-confirmed ones, which outrank unverified ones, all else equal.
TRUST_BOOST = {"human-reviewed": 1.2, "machine-confirmed": 1.1, "unverified": 1.0}

#: Qwen3-Embedding query instruction. Documents are embedded bare; only
#: the query gets the prefix (worth 1-5 MTEB points on the model card).
#: ``MEE_KNOW_EMBED_QUERY_INSTRUCTION=''`` disables it for other models.
DEFAULT_EMBED_QUERY_INSTRUCTION = "Given a question, retrieve relevant notes that answer it"

#: Long notes are embedded as overlapping passages instead of being cut at
#: ``body[:6000]``; the best-scoring chunk represents the note.
EMBED_CHUNK_CHARS = 1200
EMBED_CHUNK_OVERLAP = 150
EMBED_MAX_CHUNKS = 8

#: Obsidian keeps its config, workspace and plugins in dotted folders inside
#: the vault; they must never be indexed, linted or reviewed as notes.
SKIP_DIRS = {
    ".git", ".obsidian", ".trash", "node_modules", "__pycache__",
    ".venv", "venv", "dist", "build",
}

#: OKF v0.2 reserves these root names for the catalog and the event log;
#: they are generated metadata, not notes to index or lint.
OKF_RESERVED = {"index.md", "log.md"}

#: The briefing is read on every chat request by agents without hooks, so it
#: has a much smaller budget than an injected block.
DEFAULT_BRIEFING_BYTES = 3000
BRIEFING_START = "<!-- MEE-KNOW:START -->"
BRIEFING_END = "<!-- MEE-KNOW:END -->"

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
BRIEFING_BYTES = env_int("MEE_KNOW_BRIEFING_BYTES", DEFAULT_BRIEFING_BYTES)
MAX_FILES = env_int("MEE_KNOW_RESULT_FILES", 6, minimum=1)
DEBUG = bool(env("MEE_KNOW_DEBUG"))
EMBED_URL = env("MEE_KNOW_EMBED_URL", "http://127.0.0.1:8000/v1/embeddings")
EMBED_MODEL = env("MEE_KNOW_EMBED_MODEL", "text-embedding-qwen3-embedding-0.6b")
EMBED_KEY = env("MEE_KNOW_EMBED_KEY", "mtplx")
#: Seconds. Must stay well below the hooks' timeout: a slow endpoint falls back
#: to words instead of eating the user's turn.
EMBED_TIMEOUT = env_int("MEE_KNOW_EMBED_TIMEOUT_S", 3, minimum=1)
# An explicitly empty value disables the prefix (other embedding models).
EMBED_QUERY_INSTRUCTION = (
    os.environ["MEE_KNOW_EMBED_QUERY_INSTRUCTION"].strip()
    if "MEE_KNOW_EMBED_QUERY_INSTRUCTION" in os.environ
    else DEFAULT_EMBED_QUERY_INSTRUCTION
)


def log_dir() -> Path:
    folder = env("MEE_KNOW_LOG_DIR")
    return Path(folder).expanduser() if folder else BASE / ".mee-log"
