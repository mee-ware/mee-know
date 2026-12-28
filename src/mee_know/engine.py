"""The engine: decision (search or reuse), search, and the rendered block."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Sequence, Tuple

from . import config, render, state, text
from .index import Index


def named_area(question: str, areas: Sequence[str]) -> str:
    folded = text.fold(question)
    for area in sorted(areas, key=len, reverse=True):
        stems = {text.fold(area)}
        if len(area) > 4:
            stems.add(text.fold(area)[:-1])
        if any(len(stem) >= 4 and stem in folded for stem in stems):
            return area
    return ""


def result_area(matches: Sequence[Tuple[str, int, str]], areas: Sequence[str]) -> str:
    counts: Dict[str, int] = {}
    for path, _number, _line in matches:
        head, _sep, rest = path.partition("/")
        if rest and head in areas:
            counts[head] = counts.get(head, 0) + 1
    if not counts:
        return ""
    return max(counts, key=lambda name: counts[name])


def fallback_area(cached: Dict[str, Any], areas: Sequence[str]) -> str:
    last = str(cached.get("area") or "")
    if last and last in areas:
        return last
    return "general"


def planned_area(question: str, cached: Dict[str, Any], areas: Sequence[str]) -> str:
    return named_area(question, areas) or fallback_area(cached, areas)


def final_area(
    question: str,
    cached: Dict[str, Any],
    areas: Sequence[str],
    matches: Sequence[Tuple[str, int, str]],
) -> str:
    return (
        named_area(question, areas)
        or result_area(matches, areas)
        or fallback_area(cached, areas)
    )


def _stale_block(cached: Dict[str, Any]) -> bool:
    if config.MAX_AGE_DAYS <= 0:
        return False
    try:
        saved = float(cached.get("saved") or 0)
    except (TypeError, ValueError):
        return False
    return saved <= 0 or (time.time() - saved) > config.MAX_AGE_DAYS * 86400


def build(
    question: str,
    session: str,
    use_cache: bool = True,
    explain: bool = False,
) -> Dict[str, Any]:
    """Return {decision, area, block, results, explain, dropped}."""
    info: Dict[str, Any] = {"session": session, "question": question}
    index = Index(state.connect())
    stats = index.refresh()
    areas = index.areas()
    terms = text.terms(question)
    cached = state.read_block(session) if use_cache else {}
    planned = planned_area(question, cached, areas)
    info.update({
        "stamp": stats.stamp,
        "terms": terms,
        "planned_area": planned,
        "cached_area": cached.get("area"),
        "refresh": stats.as_dict(),
    })

    reused = bool(
        cached.get("block")
        and cached.get("area") == planned
        and cached.get("mtime") == stats.stamp
        and not _stale_block(cached)
        and text.similar_to(terms, cached.get("terms"))
    )
    info["reused"] = reused
    if reused:
        block = render.cap_block(str(cached["block"]))
        state.set_gate(session, "ready")
        index.live_rows()
        info["decision"] = "reuse"
        return {
            "decision": "reuse", "area": planned, "block": block,
            "results": [], "explain": info if explain else None, "dropped": {},
            "counters": _counters(index),
        }

    matches = index.find(question, explain=info if explain else None)
    area = final_area(question, cached, areas, matches)
    block, dropped = render.assemble(
        areas=areas,
        area=area,
        map_lines=index.map_lines(config.MAP_LIMIT),
        status=render.status_lines(area, config.STATUS_FILE),
        triggers=render.trigger_lines(index.triggered(question)),
        results=render.results_lines(question, terms, matches, config.MAX_FILES),
    )
    state.write_block(session, area, stats.stamp, block, terms)
    state.set_gate(session, "ready")
    info.update({
        "decision": "search",
        "area": area,
        "matches": len(matches),
        "superseded": index.superseded,
        "unverifiable": index.unverifiable,
        "sources_stat": index.digests.stats,
        "sources_hashed": index.digests.hashed,
        "dropped": dropped,
        "block_bytes": len(block.encode("utf-8")),
    })
    return {
        "decision": "search", "area": area, "block": block,
        "results": matches, "explain": info if explain else None, "dropped": dropped,
        "counters": _counters(index),
    }


def _counters(index: Index) -> Dict[str, Any]:
    return {
        "superseded": list(index.superseded),
        "stale": [name for name, reason in index.unverifiable if reason == "stale"],
        "unverifiable": list(index.unverifiable),
        "sources_stat": index.digests.stats,
        "sources_hashed": index.digests.hashed,
    }


def search(question: str) -> List[Tuple[str, int, str]]:
    index = Index(state.connect())
    index.refresh()
    return index.find(question)


def memory_summary() -> Dict[str, Any]:
    index = Index(state.connect())
    stats = index.refresh()
    return {
        "notes": stats.scanned,
        "parsed": stats.parsed,
        "areas": index.areas(),
        "superseded": len(index.superseded),
    }
