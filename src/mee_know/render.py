"""Render the block, and keep it inside its byte budget the right way round.

The budget is spent by priority, not by cutting the tail: the search results are
the reason the block exists, so they are trimmed last, and when anything is left
out the model is told so in the block itself (the pattern is gptme's
``_include_paths``: a document the model never saw must not be answered from the
others). The old tail cut used to delete STATUS and RESULTS while keeping 12 KB
of trigger text.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import config, text

CUT_MARKER = "... [mee-know: block cut at {cap} bytes (MEE_KNOW_MAX_BYTES)]"


def _size(line: str) -> int:
    return len(line.encode("utf-8"))


def _chars(lines: Sequence[str]) -> int:
    return sum(_size(line) + 1 for line in lines)


def _now() -> str:
    return time.strftime("%d/%m %H:%M")


# --- sections ---------------------------------------------------------------

def status_sections(raw: str) -> List[str]:
    lines = raw.split("\n")
    start = next((i for i, line in enumerate(lines) if re.match(r"^##\s", line)), None)
    if start is None:
        start = next((i for i, line in enumerate(lines) if re.match(r"^#{1,6}\s", line)), None)
    if start is None:
        parts = [part.strip() for part in re.split(r"\n\s*\n", raw.strip()) if part.strip()]
        return parts[:2]
    sections: List[str] = []
    current: Optional[List[str]] = None
    for line in lines[start:]:
        if re.match(r"^#{1,6}\s", line):
            if current:
                sections.append("\n".join(current).strip())
            current = [line]
        elif current is not None:
            current.append(line)
    if current:
        sections.append("\n".join(current).strip())
    return [section for section in sections if section][:2]


def status_lines(area: str, status_path) -> List[str]:
    """Empty when there is no status: the STATUS block is optional."""
    try:
        raw = status_path.read_text(encoding="utf-8")
    except OSError:
        return []
    raw = raw.replace("\r\n", "\n")
    sections = status_sections(raw)
    if not sections:
        return []
    if area:
        for part in [piece.strip() for piece in re.split(r"(?m)^(?=#)", raw) if piece.strip()]:
            head = part.split("\n")[0].lower()
            if area.lower() in head and part not in sections:
                sections.append(part[:1500])
                break
    out = ["", config.STATUS_HEADER, ""]
    out.append(text.truncate_at_word(sections[0], config.STATUS_FIRST_SECTION_CHARS))
    for section in sections[1:]:
        out.extend(["", text.truncate_at_word(section, config.STATUS_SECTION_CHARS)])
    return out


def door_lines(
    areas: Sequence[str],
    area: str,
    map_lines: Sequence[str],
    searched_at: Optional[str] = None,
    map_note: str = "",
) -> List[str]:
    lines = [
        config.DOOR_HEADER,
        config.RULE,
        "Areas: " + (", ".join(areas) if areas else "-"),
    ]
    if map_lines:
        lines.append("Map:")
        lines.extend(map_lines)
    elif map_note:
        lines.append(map_note)
    else:
        lines.append("Map: (no notes in {})".format(config.BASE))
    lines.append("Area: {}. Searched: {}.".format(area or "general", searched_at or _now()))
    return lines


def trigger_lines(triggered: Sequence[Tuple[str, str]]) -> List[str]:
    if not triggered:
        return []
    out = ["", config.TRIGGER_HEADER, ""]
    for path, body in triggered:
        out.append("### {}".format(path))
        out.append(body)
        out.append("")
    return out


def results_lines(
    question: str,
    terms: Sequence[str],
    matches: Sequence[Tuple[str, int, str]],
    limit: int,
) -> List[str]:
    if not terms:
        return ["", "--- RESULTS (0 files) ---", "",
                'no searchable words in the question: "{}"'.format(question)]
    if not matches:
        return ["", "--- RESULTS (0 files) ---", "",
                'no results for "{}" in the whole memory ({}).'.format(question, config.BASE)]
    by_file: Dict[str, List[Tuple[int, str]]] = {}
    order: List[str] = []
    for path, number, line in matches:
        if path not in by_file:
            by_file[path] = []
            order.append(path)
        by_file[path].append((number, line))
    shown = order[:limit]
    out = ["", config.RESULTS_HEADER.format(count=len(shown)), ""]
    for path in shown:
        for number, line in by_file[path][: config.MAX_FILE_LINES]:
            out.append("{}:{}: {}".format(path, number, line))
    if len(order) > len(shown):
        out.append("({} more file(s) with results, not shown)".format(len(order) - len(shown)))
    return out


# --- budget -----------------------------------------------------------------

def _trim_status(lines: List[str]) -> bool:
    """Drop the last content line of the status, keeping its header."""
    for index in range(len(lines) - 1, 3, -1):
        if lines[index].strip():
            del lines[index]
            return True
    if len(lines) > 3:
        del lines[3:]
        return True
    return False


def _trim_results(lines: List[str]) -> bool:
    """Drop the last result line; never below one file with its line."""
    kept = [line for line in lines if re.match(r"^[^ :]+:\d+: ", line)]
    if len(kept) <= 1:
        return False
    for index in range(len(lines) - 1, 3, -1):
        if lines[index].strip():
            del lines[index]
            return True
    return False


def _shrink_trigger(triggers: List[str], floor: int = 400) -> bool:
    """Halve the longest trigger body; never below ``floor`` characters.

    Dropping a whole trigger note is the coarse move; a single long note used to
    be undroppable, so the budget fell through to the map, the status and
    finally the results. Shrinking first keeps every section alive.
    """
    best = -1
    best_len = floor
    for index, line in enumerate(triggers):
        if line.startswith("### ") or not line.strip():
            continue
        if len(line) > best_len:
            best, best_len = index, len(line)
    if best < 0:
        return False
    line = triggers[best]
    triggers[best] = line[: max(floor, len(line) // 2)].rstrip()
    return True


def _drop_one_trigger(triggers: List[str]) -> bool:
    positions = [index for index, line in enumerate(triggers) if line.startswith("### ")]
    if len(positions) <= 1:
        return False
    del triggers[positions[-1]:]
    return True


def _notice(dropped: Dict[str, Any]) -> str:
    parts = []
    if dropped["triggers"]:
        parts.append("{} trigger note(s)".format(dropped["triggers"]))
    if dropped.get("trigger_text"):
        parts.append("part of the trigger text")
    if dropped["status"]:
        parts.append("the status")
    if dropped["map"]:
        parts.append("{} map line(s)".format(dropped["map"]))
    if dropped["results"]:
        parts.append("{} result line(s)".format(dropped["results"]))
    if not parts:
        return ""
    return ("(mee-know: left out {} to fit MEE_KNOW_MAX_BYTES; "
            "say that you did not see them.)".format(", ".join(parts)))


def _hard_cut(body: str, cap: int) -> str:
    marker = CUT_MARKER.format(cap=cap)
    if cap <= _size(marker):
        return marker[:cap]
    room = cap - _size(marker) - 1
    kept: List[str] = []
    used = 0
    for line in body.split("\n"):
        size = _size(line) + 1
        if used + size > room:
            break
        kept.append(line)
        used += size
    return "\n".join(kept) + "\n" + marker


def assemble(
    areas: Sequence[str],
    area: str,
    map_lines: Sequence[str],
    status: List[str],
    triggers: List[str],
    results: List[str],
    cap: Optional[int] = None,
    searched_at: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Build the block, trimming by priority, and say what was left out."""
    cap = config.MAX_BYTES if cap is None else cap
    maps = list(map_lines)
    status = list(status)
    triggers = list(triggers)
    results = list(results)
    dropped = {"triggers": 0, "trigger_text": 0, "status": 0, "map": 0,
               "results": 0, "cut": False}

    def door() -> List[str]:
        note = ""
        if not maps and dropped["map"]:
            note = "Map: ({} line(s) left out to fit the budget)".format(dropped["map"])
        return door_lines(areas, area, maps, searched_at, note)

    def total() -> int:
        return _chars(door() + status + triggers + results) + 4

    guard = 0
    while cap and total() > cap and guard < 2000:
        guard += 1
        if _shrink_trigger(triggers):
            dropped["trigger_text"] += 1
            continue
        if _drop_one_trigger(triggers):
            dropped["triggers"] += 1
            continue
        if maps:
            maps.pop()
            dropped["map"] += 1
            continue
        if _trim_status(status):
            dropped["status"] += 1
            continue
        if _trim_results(results):
            dropped["results"] += 1
            continue
        break

    body = "\n".join(door() + status + triggers + results)
    trimmed = any(dropped[key] for key in
                  ("triggers", "trigger_text", "status", "map", "results"))
    if trimmed:
        body += "\n" + _notice(dropped)
    if cap and _size(body) + 1 > cap:
        return _hard_cut(body, cap), dict(dropped, cut=True)
    if trimmed:
        body += "\n" + CUT_MARKER.format(cap=cap)
        dropped["cut"] = True
    return body + "\n", dropped


def cap_block(block: str, cap: Optional[int] = None) -> str:
    """Last-resort guard used on the reuse path: same marker, same limit."""
    cap = config.MAX_BYTES if cap is None else cap
    if not cap or _size(block) <= cap:
        return block
    return _hard_cut(block.rstrip("\n"), cap)
