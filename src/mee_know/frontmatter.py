"""Markdown notes: read them, split the frontmatter, write it back.

Three tolerances that the audit asked for, because a note written on Windows or
saved by a tool that adds a BOM used to lose its whole frontmatter - and with it
``status: superseded`` and ``source_hash``:

* a UTF-8 BOM is eaten (``utf-8-sig``) and a stray one at the start is dropped;
* ``\\r\\n`` and a lone ``\\r`` become ``\\n``;
* leading blank lines before ``---`` are allowed, and the closing delimiter is
  matched on a whole line, so trailing spaces do not break it.

On top of the flat ``split()`` (kept for backward compatibility) this module
parses the OKF v0.2 subset mee-know uses: ``type``, ``tags``, ``sources``,
``generated``, ``verified``, ``status`` and ``stale_after``. The parser is a
small indentation-aware subset of YAML, standard library only, and it never
raises: malformed frontmatter yields defaults plus lint issues.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

BOM = "\ufeff"

#: OKF v0.2 lifecycle values (SPEC §5.4). Absent ``status`` means ``stable``.
OKF_STATUSES = frozenset({"draft", "stable", "deprecated"})

#: Pre-OKF values that mean the same as ``deprecated``. Kept so old notes
#: keep working without a rewrite.
LEGACY_SUPERSEDED = frozenset({"superseded", "obsoleta", "obsoleto"})

#: Trust tiers derived from ``verified`` (OKF SPEC §5.3).
TRUST_UNVERIFIED = "unverified"
TRUST_MACHINE = "machine-confirmed"
TRUST_HUMAN = "human-reviewed"


def read_text(path: Path) -> str:
    try:
        raw = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""
    return normalize(raw)


def normalize(raw: str) -> str:
    if raw.startswith(BOM):
        raw = raw[1:]
    if "\r" in raw:
        raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    return raw


def _delimiter_bounds(lines: List[str]) -> Optional[Tuple[int, int]]:
    """(first, last) line index of the frontmatter block, or None."""
    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    if start >= len(lines) or lines[start].strip() not in ("---", "+++"):
        return None
    marker = lines[start].strip()
    for index in range(start + 1, len(lines)):
        if lines[index].strip() == marker:
            return start, index
    return None


def split(text: str) -> Tuple[Dict[str, str], str]:
    """Frontmatter top-level keys as a flat dict, plus the body.

    Indented lines belong to nested OKF YAML (``generated``, ``verified``,
    ``sources``) or to a block list; flat parsers used to read their ``title:``
    or ``status:`` as top-level keys and silently overwrote the real ones.
    ``parse_okf`` handles those lines instead.
    """
    text = normalize(text)
    meta: Dict[str, str] = {}
    lines = text.split("\n")
    bounds = _delimiter_bounds(lines)
    if bounds is None:
        return meta, text.lstrip("\n")
    first, last = bounds
    for line in lines[first + 1 : last]:
        if ":" not in line or line[:1].isspace() or line.lstrip().startswith("- "):
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        if key:
            meta[key] = value.strip().strip('"').strip("'")
    body = "\n".join(lines[last + 1 :])
    return meta, body.lstrip("\n")


def body_lines(text: str) -> List[str]:
    return split(text)[1].split("\n")


def first_heading(body: str) -> str:
    for line in body.split("\n"):
        if re.match(r"^#{1,6}\s", line):
            return re.sub(r"^#{1,6}\s+", "", line).strip()
        if line.strip():
            break
    return ""


def title_of(meta: Dict[str, str], body: str, stem: str) -> str:
    return meta.get("title") or meta.get("name") or first_heading(body) or stem


def aliases_of(meta: Dict[str, str]) -> List[str]:
    raw = meta.get("aliases") or meta.get("alias") or ""
    raw = raw.strip().lstrip("[").rstrip("]")
    return [part.strip().strip('"').strip("'") for part in raw.split(",") if part.strip()]


def set_fields(text: str, updates: Dict[str, str], drop: Iterable[str] = ()) -> str:
    """Rewrite the frontmatter, keeping the other lines and the body intact."""
    text = normalize(text)
    lines = text.split("\n")
    bounds = _delimiter_bounds(lines)
    drop = {name.lower() for name in drop}
    if bounds is None:
        head: List[str] = []
        body = text
    else:
        first, last = bounds
        head = lines[first + 1 : last]
        body = "\n".join(lines[last + 1 :])
    kept: List[str] = []
    for line in head:
        nested = line[:1].isspace() or line.lstrip().startswith("- ")
        key = line.split(":", 1)[0].strip().lower() if ":" in line and not nested else ""
        if key and (key in drop or key in updates):
            continue
        kept.append(line)
    while kept and not kept[0].strip():
        kept.pop(0)
    while kept and not kept[-1].strip():
        kept.pop()
    for key, value in updates.items():
        kept.append("{}: {}".format(key, value))
    return "---\n" + "\n".join(kept) + "\n---\n" + body.lstrip("\n")


# --- OKF v0.2 subset ---------------------------------------------------------
#
# Only the shapes OKF v0.2 uses for the fields mee-know reads:
#
#   type: Note
#   tags: [sales, orders]            (or a block list)
#   status: stable                   (draft | stable | deprecated)
#   stale_after: 2026-09-23T00:00:00Z
#   generated: {by: human:alice, at: 2026-06-20T22:53:05Z}
#   verified: {by: human:alice, at: 2026-06-25T09:00:00Z}
#   verified:
#     - {by: human:alice, at: 2026-06-25T09:00:00Z}
#     - {by: process:nightly, at: 2026-06-26T02:00:00Z}
#   sources:
#     - id: ga4-schema
#       resource: https://example.com/schema
#       title: GA4 schema
#
# Anything else is ignored. The parser never raises.


def normalize_status(raw: str) -> str:
    """OKF lifecycle value; legacy ``superseded`` means ``deprecated``."""
    value = (raw or "").strip().casefold()
    if not value:
        return "stable"
    if value in LEGACY_SUPERSEDED:
        return "deprecated"
    return value


def trust_tier(verified: List[Dict[str, str]]) -> str:
    """OKF SPEC §5.3: unverified < machine-confirmed < human-reviewed."""
    if not verified:
        return TRUST_UNVERIFIED
    for entry in verified:
        if str(entry.get("by") or "").strip().startswith("human:"):
            return TRUST_HUMAN
    return TRUST_MACHINE


def parse_instant(raw: str) -> Optional[datetime]:
    """ISO 8601 instant with explicit offset (``Z`` allowed), or None."""
    value = (raw or "").strip()
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00").replace("z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def is_stale_after(raw: str, now: Optional[datetime] = None) -> bool:
    """True when ``stale_after`` is present, parseable, and in the past."""
    instant = parse_instant(raw)
    if instant is None:
        return False
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment >= instant


def _clean(value: str) -> str:
    return value.strip().strip('"').strip("'")


def _parse_inline(value: str) -> Any:
    """One inline YAML value: ``[a, b]``, ``{k: v}``, or a plain string."""
    text = value.strip()
    if not text:
        return ""
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_clean(part) for part in inner.split(",") if part.strip()]
    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        out: Dict[str, str] = {}
        if inner:
            for part in inner.split(","):
                if ":" not in part:
                    continue
                key, val = part.split(":", 1)
                key = key.strip().lower()
                if key:
                    out[key] = _clean(val)
        return out
    return _clean(text)


def _frontmatter_lines(raw: str) -> List[str]:
    text = normalize(raw)
    lines = text.split("\n")
    bounds = _delimiter_bounds(lines)
    if bounds is None:
        return []
    first, last = bounds
    return lines[first + 1 : last]


def parse_okf(raw: str) -> Dict[str, Any]:
    """Parse the OKF v0.2 fields from a note's frontmatter.

    Returns a dict with ``type``, ``tags`` (list), ``status`` (normalized),
    ``stale_after``, ``generated_by``, ``generated_at``, ``verified`` (list
    of ``{by, at}``), ``sources`` (list of dicts), ``trust`` and ``issues``
    (lint warnings). Never raises; malformed input yields defaults.
    """
    okf: Dict[str, Any] = {
        "type": "Note",
        "tags": [],
        "status": "stable",
        "stale_after": "",
        "generated_by": "",
        "generated_at": "",
        "verified": [],
        "sources": [],
        "trust": TRUST_UNVERIFIED,
        "issues": [],
    }
    try:
        lines = _frontmatter_lines(raw)
    except Exception:  # noqa: BLE001 - a parser must never break search
        return okf
    if not lines:
        okf["issues"].append("missing type (OKF requires type; defaulting to Note)")
        return okf

    seen_type = False
    current_key = ""
    current_list: Optional[List[Any]] = None
    current_map: Optional[Dict[str, str]] = None

    def flush_map() -> None:
        nonlocal current_map
        if current_key == "generated" and current_map is not None:
            okf["generated_by"] = current_map.get("by", "")
            okf["generated_at"] = current_map.get("at", "")
        current_map = None

    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if indent == 0:
            flush_map()
            current_list = None
            if ":" not in stripped:
                current_key = ""
                continue
            key, value = stripped.split(":", 1)
            key = key.strip().lower()
            value = value.strip()
            current_key = key
            if key == "type":
                seen_type = True
                okf["type"] = _clean(value) or "Note"
            elif key == "status":
                raw_status = _clean(value).casefold()
                okf["status"] = normalize_status(raw_status)
                if raw_status and raw_status not in OKF_STATUSES and raw_status not in LEGACY_SUPERSEDED:
                    okf["issues"].append("invalid status: {} (want draft|stable|deprecated)".format(raw_status))
            elif key == "stale_after":
                okf["stale_after"] = _clean(value)
                if okf["stale_after"] and parse_instant(okf["stale_after"]) is None:
                    okf["issues"].append("invalid stale_after: {} (want ISO 8601)".format(okf["stale_after"]))
            elif key == "tags":
                parsed = _parse_inline(value)
                if isinstance(parsed, list):
                    okf["tags"] = [str(item) for item in parsed]
                elif parsed:
                    okf["tags"] = [str(parsed)]
                else:
                    current_list = okf["tags"]
            elif key == "generated":
                parsed = _parse_inline(value)
                if isinstance(parsed, dict):
                    okf["generated_by"] = parsed.get("by", "")
                    okf["generated_at"] = parsed.get("at", "")
                else:
                    current_map = {}
            elif key == "verified":
                parsed = _parse_inline(value)
                if isinstance(parsed, dict):
                    okf["verified"] = [parsed]
                elif isinstance(parsed, list):
                    okf["verified"] = [item for item in parsed if isinstance(item, dict)]
                else:
                    current_list = okf["verified"]
            elif key == "sources":
                parsed = _parse_inline(value)
                if isinstance(parsed, list):
                    okf["sources"] = [item for item in parsed if isinstance(item, dict)]
                elif isinstance(parsed, dict):
                    okf["sources"] = [parsed]
                else:
                    current_list = okf["sources"]
            else:
                current_key = key
            continue
        # Indented lines: block list items or block map entries.
        if stripped.startswith("- "):
            item_text = stripped[2:].strip()
            parsed = _parse_inline(item_text)
            if isinstance(parsed, str) and ":" in item_text:
                # ``- id: widget-spec`` starts a block map entry whose
                # remaining keys are the following indented lines.
                key, value = item_text.split(":", 1)
                parsed = {key.strip().lower(): _clean(value)}
            if current_key == "tags" and current_list is okf["tags"]:
                if isinstance(parsed, str) and parsed:
                    okf["tags"].append(parsed)
                continue
            if current_key in ("verified", "sources") and current_list is not None:
                if isinstance(parsed, dict):
                    current_list.append(parsed)
                elif isinstance(parsed, str) and parsed:
                    current_list.append({"resource": parsed} if current_key == "sources" else {"by": parsed})
                continue
            continue
        if ":" in stripped:
            key, value = stripped.split(":", 1)
            key = key.strip().lower()
            value = _clean(value)
            if current_key == "generated":
                if current_map is None:
                    current_map = {}
                current_map[key] = value
            elif current_key in ("verified", "sources") and current_list:
                last = current_list[-1]
                if isinstance(last, dict):
                    last[key] = value
            continue
    flush_map()
    if not seen_type:
        okf["issues"].append("missing type (OKF requires type; defaulting to Note)")
    for entry in okf["verified"]:
        if not isinstance(entry, dict) or not entry.get("by"):
            okf["issues"].append("invalid verified entry (want {by, at})")
            break
    okf["trust"] = trust_tier(okf["verified"])
    return okf
