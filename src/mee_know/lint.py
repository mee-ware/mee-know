"""Lint: broken and ambiguous ``[[links]]``, frontmatter, duplicates, sources.

Link resolution is explicit and never first-wins: a wikilink is resolved by
relative path, then by unique file name, then by a unique name/title/alias. When
a target matches more than one note the lint says so instead of silently
picking the first (the old behaviour made a real ambiguity invisible, the same
problem Obsidian's ``getFirstLinkpathDest`` has to solve in dataview).
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import config, frontmatter, sources

LINK_RE = re.compile(r"\[\[([^\]|#]+)")
REGEX_CHARS = set("()[]{}+*?^$\\")


def note_files() -> List[Path]:
    base = config.BASE
    if not base.is_dir():
        return []
    found: List[Path] = []
    for root, dirs, files in os.walk(str(base), followlinks=False):
        dirs[:] = sorted(
            name for name in dirs
            if not name.startswith(".") and name not in config.SKIP_DIRS
        )
        for name in sorted(files):
            if name.endswith(".md") and not (
                name.lower() in config.OKF_RESERVED and Path(root) == config.BASE
            ):
                found.append(Path(root) / name)
    return found


def _rel(path: Path) -> str:
    """A note path relative to the memory, always with forward slashes.

    The block, the results, the state and the [[links]] all quote this string:
    on Windows ``str(Path)`` yields backslashes, and a note linked as
    ``[[booking/x]]`` would then not resolve, nor would the same state file work
    on two systems.
    """
    try:
        return path.relative_to(config.BASE).as_posix()
    except ValueError:
        return path.as_posix()


def _candidate_keys(meta: Dict[str, str], body: str, path: Path) -> List[str]:
    keys = [path.stem, frontmatter.title_of(meta, body, path.stem)]
    keys.extend(frontmatter.aliases_of(meta))
    for field in ("name", "title"):
        value = (meta.get(field) or "").strip()
        if value:
            keys.append(value)
    return [key for key in dict.fromkeys(keys) if key]


def report() -> Dict[str, Any]:
    paths = note_files()
    records: List[Tuple[Path, Dict[str, str], str, str]] = []
    missing: List[str] = []
    stale: List[str] = []
    unverifiable: List[str] = []
    trigger_warnings: List[str] = []
    okf_issues: List[str] = []
    cache = sources.DigestCache(_NullDb())
    for path in paths:
        raw = frontmatter.read_text(path)
        meta, body = frontmatter.split(raw)
        records.append((path, meta, body, raw))
        okf = frontmatter.parse_okf(raw)
        for issue in okf["issues"]:
            okf_issues.append("{} -> {}".format(_rel(path), issue))
        if frontmatter.is_stale_after(okf["stale_after"]):
            okf_issues.append("{} -> stale_after passed ({})".format(
                _rel(path), okf["stale_after"]))
        if not (meta.get("name") or meta.get("title")) or not meta.get("description"):
            missing.append(_rel(path))
        # A note with no source has nothing to verify: only notes that *follow*
        # a file can have an unverifiable or stale one.
        if not (meta.get("source") or "").strip():
            continue
        reason = sources.unverifiable_reason(
            sources.resolve_source(meta.get("source") or "", meta, path)
        )
        if reason and reason != "missing":
            unverifiable.append("{} -> {} ({})".format(_rel(path), meta.get("source"), reason))
        elif cache.is_stale(meta, path):
            stale.append("{} -> {}".format(_rel(path), (meta.get("source") or "").strip()))
        trigger = (meta.get("trigger") or "").strip()
        if trigger and any(char in REGEX_CHARS for char in trigger):
            trigger_warnings.append(
                "{} -> trigger is matched literally now, not as a regex: {}".format(
                    _rel(path), trigger
                )
            )

    by_path: Dict[str, str] = {}
    by_stem: Dict[str, List[str]] = {}
    by_key: Dict[str, List[str]] = {}
    for path, meta, body, _raw in records:
        rel = _rel(path)
        stem = path.stem
        by_path[rel] = stem
        by_path[stem] = stem
        by_stem.setdefault(stem.casefold(), []).append(stem)
        for key in _candidate_keys(meta, body, path):
            by_key.setdefault(key.casefold(), []).append(stem)

    broken: List[str] = []
    ambiguous: List[str] = []
    inbound: Dict[str, int] = {stem: 0 for path, stem in by_path.items() if "/" not in stem}
    #: Obsidian backlinks: note stem -> notes that link to it. The lint already
    #: resolves wikilinks unambiguously, so this is exact, not a guess.
    backlinks: Dict[str, List[str]] = {stem: [] for stem in inbound}
    for path, _meta, _body, raw in records:
        stem = path.stem
        for match in LINK_RE.finditer(raw):
            target = match.group(1).strip()
            if not target:
                continue
            resolved, problem = _resolve(target, by_path, by_stem, by_key)
            if problem == "broken":
                broken.append("{} -> [[{}]]".format(_rel(path), target))
            elif problem == "ambiguous":
                ambiguous.append("{} -> [[{}]] matches {}".format(
                    _rel(path), target, ", ".join(resolved)))
            else:
                for real in resolved:
                    if real != stem:
                        inbound[real] = inbound.get(real, 0) + 1
                        backlinks.setdefault(real, []).append(_rel(path))

    by_name: Dict[str, List[str]] = {}
    for path, meta, _body, _raw in records:
        for field in ("name", "title"):
            value = (meta.get(field) or "").strip().casefold()
            if value:
                by_name.setdefault(value, []).append(path.stem)
    duplicates = sorted(
        sorted(set(stems)) for stems in by_name.values() if len(set(stems)) > 1
    )
    orphans = sorted(stem for stem, count in inbound.items() if count == 0)
    return {
        "notes": len(records),
        "broken_links": broken,
        "ambiguous_links": ambiguous,
        "missing_frontmatter": missing,
        "duplicate_names": duplicates,
        "orphans": orphans,
        "backlinks": {stem: sorted(set(sources)) for stem, sources in backlinks.items()},
        "stale_sources": stale,
        "unverifiable_sources": unverifiable,
        "trigger_warnings": trigger_warnings,
        "okf_issues": okf_issues,
    }


def _resolve(
    target: str,
    by_path: Dict[str, str],
    by_stem: Dict[str, List[str]],
    by_key: Dict[str, List[str]],
) -> Tuple[List[str], str]:
    key = target.strip().replace("\\", "/")
    bare = key[:-3] if key.lower().endswith(".md") else key
    for candidate in (key, bare, Path(bare).name):
        stem = by_path.get(candidate)
        if stem:
            return [stem], ""
    folded = Path(bare).name.casefold()
    for table in (by_stem, by_key):
        hits = sorted(set(table.get(folded, [])))
        if len(hits) == 1:
            return hits, ""
        if len(hits) > 1:
            return hits, "ambiguous"
    return [], "broken"


def has_errors(result: Dict[str, Any]) -> bool:
    return bool(
        result["broken_links"]
        or result["ambiguous_links"]
        or result["missing_frontmatter"]
        or result["duplicate_names"]
        or result["stale_sources"]
    )


class _NullDb:
    """Minimal stand-in so lint can reuse DigestCache without an index."""

    def execute(self, *_args: Any, **_kwargs: Any) -> Any:
        class _Empty:
            def fetchone(self) -> None:
                return None

            def fetchall(self) -> list:
                return []

        return _Empty()
