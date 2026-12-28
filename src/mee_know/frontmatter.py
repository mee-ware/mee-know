"""Markdown notes: read them, split the frontmatter, write it back.

Three tolerances that the audit asked for, because a note written on Windows or
saved by a tool that adds a BOM used to lose its whole frontmatter - and with it
``status: superseded`` and ``source_hash``:

* a UTF-8 BOM is eaten (``utf-8-sig``) and a stray one at the start is dropped;
* ``\\r\\n`` and a lone ``\\r`` become ``\\n``;
* leading blank lines before ``---`` are allowed, and the closing delimiter is
  matched on a whole line, so trailing spaces do not break it.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

BOM = "\ufeff"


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
    """Frontmatter as a flat dict (first colon wins) plus the body."""
    text = normalize(text)
    meta: Dict[str, str] = {}
    lines = text.split("\n")
    bounds = _delimiter_bounds(lines)
    if bounds is None:
        return meta, text.lstrip("\n")
    first, last = bounds
    for line in lines[first + 1 : last]:
        if ":" not in line:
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
        key = line.split(":", 1)[0].strip().lower() if ":" in line else ""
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
