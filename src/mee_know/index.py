"""The index: one walk per message, zero re-reads of unchanged notes.

Every note is parsed once and kept in SQLite (frontmatter fields, body, token
count and postings). A message then costs one ``os.walk`` plus one ``stat`` per
note - the corpus is not read again, which is what the audit measured at 3-10
full reads per note per message before.
"""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import struct
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import config, frontmatter, sources, text
from .embed import chunk_text, cosine, embed, embed_query

#: OKF ``status: deprecated`` plus the pre-OKF spellings kept for old notes.
SUPERSEDED = {"deprecated", "superseded", "obsoleta", "obsoleto"}
#: Chunks, not notes: a batch is one HTTP call to the local endpoint.
VECTOR_BATCH = 32
SEMANTIC_POOL = 12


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


def _first_segment(rel: str) -> str:
    """The first folder of a note path. Paths are POSIX everywhere, so this
    splits on "/" and not on os.sep (which is a backslash on Windows)."""
    return rel.split("/", 1)[0]


class Stats:
    """What a refresh did; printed by ``--explain`` and asserted by tests."""

    def __init__(self) -> None:
        self.scanned = 0
        self.parsed = 0
        self.removed = 0
        self.sources_stat = 0
        self.sources_hashed = 0
        self.stamp = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "notes_scanned": self.scanned,
            "notes_parsed": self.parsed,
            "notes_removed": self.removed,
            "sources_stat": self.sources_stat,
            "sources_hashed": self.sources_hashed,
            "stamp": self.stamp,
        }


class Index:
    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db
        self.digests = sources.DigestCache(db)
        self.stats = Stats()
        self.superseded: List[str] = []
        self.unverifiable: List[Tuple[str, str]] = []

    # -- build ---------------------------------------------------------

    def walk(self) -> List[Tuple[Path, int, int]]:
        """Every note under MEE_KNOW_DIR, with mtime_ns and size."""
        base = config.BASE
        if base.is_file():
            info = sources.file_state(base)
            if info is None or base.suffix.lower() != ".md":
                return []
            return [(base, info.st_mtime_ns, info.st_size)]
        if not base.is_dir():
            return []
        found: List[Tuple[Path, int, int]] = []
        for root, dirs, files in os.walk(str(base), followlinks=False):
            dirs[:] = sorted(
                name for name in dirs
                if not name.startswith(".") and name not in config.SKIP_DIRS
            )
            for name in sorted(files):
                if not name.lower().endswith(".md") or name.startswith("."):
                    continue
                if name.lower() in config.OKF_RESERVED and Path(root) == config.BASE:
                    continue
                path = Path(root) / name
                info = sources.file_state(path)
                if info is None:
                    continue
                found.append((path, info.st_mtime_ns, info.st_size))
        return found

    def refresh(self) -> Stats:
        stats = self.stats = Stats()
        known = {
            row["path"]: (row["mtime_ns"], row["size"])
            for row in self.db.execute("SELECT path, mtime_ns, size FROM notes")
        }
        seen = set()
        for path, mtime_ns, size in self.walk():
            rel = _rel(path)
            seen.add(rel)
            stats.scanned += 1
            previous = known.get(rel)
            if previous and previous[0] == mtime_ns and previous[1] == size:
                continue
            raw = frontmatter.read_text(path)
            self._store(rel, path, mtime_ns, size, raw)
            stats.parsed += 1
        for rel in set(known) - seen:
            self._forget(rel)
            stats.removed += 1
        self.db.commit()
        stats.stamp = self._stamp(seen)
        self.digests.stats = 0
        stats.sources_stat = 0
        return stats

    def _store(self, rel: str, path: Path, mtime_ns: int, size: int, raw: str) -> None:
        meta, body = frontmatter.split(raw)
        okf = frontmatter.parse_okf(raw)
        tokens = re.findall(r"[a-z0-9]+", text.fold(raw))
        head = " ".join(
            str(meta.get(key) or "") for key in ("name", "title", "description", "aliases")
        )
        if okf["tags"]:
            head += " " + " ".join(okf["tags"])
        head = head or (body.split("\n", 1)[0] if body else "")
        body_start = raw[: len(raw) - len(body)].count("\n") if body else 0
        self.db.execute(
            "INSERT OR REPLACE INTO notes (path, mtime_ns, size, title, description,"
            " aliases, status, trigger, source, source_hash, source_root, body,"
            " body_start, dl, head, okf_type, tags, stale_after, generated_by,"
            " generated_at, verified_by, trust, okf_sources)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                rel, mtime_ns, size,
                frontmatter.title_of(meta, body, path.stem),
                meta.get("description", ""),
                ",".join(frontmatter.aliases_of(meta)),
                frontmatter.normalize_status(meta.get("status", "")),
                meta.get("trigger", ""),
                meta.get("source", ""),
                (meta.get("source_hash") or "").strip().lower(),
                meta.get("source_root", ""),
                body, body_start, len(tokens), text.fold(head),
                okf["type"], ",".join(okf["tags"]), okf["stale_after"],
                okf["generated_by"], okf["generated_at"],
                ",".join(str(entry.get("by") or "") for entry in okf["verified"]),
                okf["trust"], json.dumps(okf["sources"], ensure_ascii=False),
            ),
        )
        self.db.execute("DELETE FROM postings WHERE path = ?", (rel,))
        self.db.executemany(
            "INSERT OR REPLACE INTO postings (term, path, tf) VALUES (?,?,?)",
            [(token, rel, count) for token, count in Counter(tokens).items()],
        )
        self.db.execute("DELETE FROM vectors WHERE path = ?", (rel,))

    def _forget(self, rel: str) -> None:
        self.db.execute("DELETE FROM notes WHERE path = ?", (rel,))
        self.db.execute("DELETE FROM postings WHERE path = ?", (rel,))
        self.db.execute("DELETE FROM vectors WHERE path = ?", (rel,))

    def _stamp(self, seen: Iterable[str]) -> float:
        """Cheap change stamp: notes, their folders, the status and the sources."""
        stamp = 0.0
        for path in (config.BASE, config.STATUS_FILE):
            info = sources.file_state(path)
            if info is not None:
                stamp = max(stamp, float(info.st_mtime))
        for rel in seen:
            path = config.BASE / rel
            info = sources.file_state(path)
            if info is not None:
                stamp = max(stamp, float(info.st_mtime))
            parent = sources.file_state(path.parent)
            if parent is not None:
                stamp = max(stamp, float(parent.st_mtime))
        for row in self.db.execute(
            "SELECT path, source, source_root FROM notes WHERE source_hash != ''"
        ):
            target = sources.resolve_source(
                row["source"],
                {"source_root": row["source_root"]},
                config.BASE / row["path"],
            )
            info = sources.file_state(target) if target else None
            if info is not None:
                stamp = max(stamp, float(info.st_mtime))
        return stamp

    # -- read ----------------------------------------------------------

    def rows(self) -> List[sqlite3.Row]:
        return list(self.db.execute("SELECT * FROM notes ORDER BY path"))

    def meta_of(self, row: sqlite3.Row) -> Dict[str, str]:
        return {
            "title": row["title"] or "",
            "description": row["description"] or "",
            "status": row["status"] or "",
            "trigger": row["trigger"] or "",
            "source": row["source"] or "",
            "source_hash": row["source_hash"] or "",
            "source_root": row["source_root"] or "",
            "aliases": row["aliases"] or "",
        }

    def live_rows(self) -> List[sqlite3.Row]:
        """Notes that may be injected: not deprecated, not stale."""
        self.superseded = []
        self.unverifiable = []
        live: List[sqlite3.Row] = []
        for row in self.rows():
            rel = row["path"]
            if (row["status"] or "") in SUPERSEDED:
                self.superseded.append(rel)
                continue
            if frontmatter.is_stale_after(row["stale_after"] or ""):
                self.unverifiable.append((rel, "stale_after"))
                continue
            if row["source_hash"]:
                note = config.BASE / rel
                reason = sources.unverifiable_reason(
                    sources.resolve_source(row["source"] or "", self.meta_of(row), note)
                )
                if reason and reason != "missing":
                    self.unverifiable.append((rel, reason))
                if self.digests.is_stale(self.meta_of(row), note):
                    self.unverifiable.append((rel, "stale"))
                    continue
            live.append(row)
        return live

    def areas(self) -> List[str]:
        if config.AREAS:
            return list(config.AREAS)
        names = []
        for row in self.db.execute("SELECT path FROM notes"):
            rel = row["path"]
            if "/" in rel:
                top = _first_segment(rel)
                if top not in names:
                    names.append(top)
        return sorted(names)

    def area_of(self, rel: str) -> str:
        top = _first_segment(rel)
        return top if top != rel and top in self.areas() else ""

    def map_lines(self, limit: int) -> List[str]:
        lines: List[str] = []
        for row in self.live_rows()[:limit]:
            name = Path(row["path"]).name
            title = text.short(row["title"] or Path(row["path"]).stem, config.MAP_TITLE_LIMIT)
            lines.append("- {} \u00b7 {}".format(name, title))
        return lines

    def triggered(self, question: str) -> List[Tuple[str, str]]:
        """Literal, bounded trigger matching. No regex, so nothing can hang."""
        needle = " " + question.casefold()[: config.MAX_QUESTION_CHARS] + " "
        out: List[Tuple[str, str]] = []
        total = 0
        for row in self.live_rows():
            phrases = _trigger_phrases(row["trigger"] or "")
            if not phrases:
                continue
            if not any(_matches(phrase, needle) for phrase in phrases):
                continue
            body = (row["body"] or "").strip()
            if not body:
                continue
            if len(out) >= config.MAX_TRIGGER_NOTES:
                break
            room = min(config.TRIGGER_CHARS, config.MAX_TRIGGER_TOTAL - total)
            if room <= 0:
                break
            piece = body[:room]
            out.append((row["path"], piece))
            total += len(piece)
        return out

    # -- scoring -------------------------------------------------------

    def _prefix_rows(self, word: str) -> List[sqlite3.Row]:
        return list(self.db.execute(
            "SELECT term, path, tf FROM postings WHERE term >= ? AND term < ?",
            (word, word + "\uffff"),
        ))

    def bm25(self, terms: Sequence[str]) -> List[Tuple[str, float]]:
        rows = list(self.db.execute("SELECT path, dl FROM notes"))
        total = len(rows)
        if not total or not terms:
            return []
        lengths = {row["path"]: row["dl"] or 1 for row in rows}
        average = sum(lengths.values()) / total or 1.0
        k1, b = 1.2, 0.75
        scores: Dict[str, float] = {}
        heads = {
            row["path"]: set((row["head"] or "").split())
            for row in self.db.execute("SELECT path, head FROM notes")
        }
        for term in terms:
            word = text.fold(term)
            family = self._prefix_rows(word)
            if not family:
                continue
            hits: Dict[str, int] = {}
            for row in family:
                hits[row["path"]] = hits.get(row["path"], 0) + row["tf"]
            df = len(hits)
            idf = math.log(1.0 + (total - df + 0.5) / (df + 0.5))
            for path, frequency in hits.items():
                length = lengths.get(path, 1) or 1
                scores[path] = scores.get(path, 0.0) + idf * (
                    frequency * (k1 + 1.0)
                ) / (frequency + k1 * (1.0 - b + b * length / average))
            for path, head in heads.items():
                if any(token.startswith(word) for token in head):
                    scores[path] = scores.get(path, 0.0) + 2.0 * idf
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))

    def keyword_score(self, terms: Sequence[str]) -> Dict[str, float]:
        """Head-hit ranking for RRF. The 8.0/1.5 only *order* this list now;
        they are no longer added to BM25 or cosine scores (see ``rrf``).
        """
        scores: Dict[str, float] = {}
        heads = {
            row["path"]: set((row["head"] or "").split())
            for row in self.db.execute("SELECT path, head FROM notes")
        }
        for term in terms:
            word = text.fold(term)
            family = self._prefix_rows(word)
            hits: Dict[str, int] = {}
            for row in family:
                hits[row["path"]] = hits.get(row["path"], 0) + row["tf"]
            for path in hits:
                in_head = any(token.startswith(word) for token in heads.get(path, ()))
                scores[path] = scores.get(path, 0.0) + (8.0 if in_head else 1.5)
        return scores

    # -- semantic ------------------------------------------------------

    def _vectors(self, path: str) -> List[List[float]]:
        """All chunk vectors of a note, in chunk order."""
        out: List[List[float]] = []
        for stored in self.db.execute(
            "SELECT dim, data FROM vectors WHERE path = ? ORDER BY chunk", (path,)
        ):
            try:
                out.append(list(struct.unpack("<%df" % stored["dim"], stored["data"])))
            except (struct.error, TypeError, ValueError):
                continue
        return out

    def _chunks(self, row: sqlite3.Row) -> List[str]:
        """Document side: title + description + tags prefix every passage."""
        head = " ".join(
            str(row[key] or "") for key in ("title", "description", "tags")
        ).strip()
        return chunk_text(row["body"] or "", head)

    def _ensure_vectors(self, rows: Sequence[sqlite3.Row]) -> bool:
        """Embed missing chunk passages in bounded batches, then cache them."""
        pending: List[Tuple[str, int, str]] = []
        for row in rows:
            stored = self._vectors(row["path"])
            for number, passage in enumerate(self._chunks(row)):
                if number < len(stored):
                    continue
                pending.append((row["path"], number, passage))
        for start in range(0, len(pending), VECTOR_BATCH):
            batch = pending[start : start + VECTOR_BATCH]
            vectors = embed([passage for _path, _number, passage in batch])
            if vectors is None or len(vectors) != len(batch):
                return False
            for (path, number, _passage), vector in zip(batch, vectors):
                if not vector:
                    return False
                self.db.execute(
                    "INSERT OR REPLACE INTO vectors (path, chunk, dim, data)"
                    " VALUES (?,?,?,?)",
                    (path, number, len(vector),
                     struct.pack("<%df" % len(vector), *vector)),
                )
            self.db.commit()
        return True

    def semantic(self, question: str, rows: Sequence[sqlite3.Row]) -> Optional[List[str]]:
        """Rank notes by their best-scoring chunk against a prefixed query."""
        if not rows:
            return None
        if not self._ensure_vectors(rows):
            return None
        query = embed_query(question)
        if not query or not query[0]:
            return None
        scored = []
        for row in rows:
            vectors = self._vectors(row["path"])
            if not vectors:
                continue
            best = max(cosine(vector, query[0]) for vector in vectors)
            scored.append((best, row["path"]))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [path for _score, path in scored[:SEMANTIC_POOL]]

    # -- Obsidian-style related notes --------------------------------------

    def _term_set(self, rel: str) -> set:
        return {
            row["term"] for row in self.db.execute(
                "SELECT term FROM postings WHERE path = ?", (rel,)
            )
        }

    def related(self, rel: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Notes close to ``rel``: cached chunk vectors, or word overlap.

        Obsidian's "Smart Connections" style without a plugin and without a
        network call: this reads the vectors already in SQLite (from a previous
        semantic search) and never asks the endpoint to embed anything. With
        no cached vectors it falls back to Jaccard over the posting terms,
        which is what ``mee-know conflicts`` does with a different threshold.
        """
        rows = {row["path"]: row for row in self.live_rows()}
        if rel not in rows:
            hits = [path for path in rows
                    if Path(path).stem.casefold() == Path(rel).stem.casefold()]
            if len(hits) != 1:
                return []
            rel = hits[0]
        vectors = {path: self._vectors(path) for path in rows}
        target = vectors.get(rel) or []
        if target:
            scored: List[Tuple[float, str]] = []
            for path, other in vectors.items():
                if path == rel or not other:
                    continue
                score = max(cosine(a, b) for a in target for b in other)
                scored.append((score, path))
            mode = "vectors"
        else:
            scored = []
            mode = "terms"
        if len(scored) < 2:
            own = self._term_set(rel)
            scored = [(text.jaccard(own, self._term_set(path)), path)
                      for path in rows if path != rel]
            mode = "terms"
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [
            {"path": path, "title": rows[path]["title"] or path,
             "score": round(score, 4), "mode": mode}
            for score, path in scored[:max(1, limit)] if score > 0
        ]

    # -- the one entry point -------------------------------------------

    def find(self, question: str, explain: Optional[Dict[str, Any]] = None) -> List[Tuple[str, int, str]]:
        terms = text.terms(question)
        live = self.live_rows()
        by_path = {row["path"]: row for row in live}
        if explain is not None:
            explain["terms"] = terms
            explain["notes_live"] = len(live)
        matches: List[Tuple[str, int, str]] = []
        semantic_names: Optional[List[str]] = None
        if config.BACKEND in ("semantic", "auto") and terms:
            semantic_names = self.semantic(question, live)
        if explain is not None:
            explain["semantic"] = semantic_names is not None
        if semantic_names is not None:
            matches = self._fuse(terms, by_path, semantic_names)
        else:
            matches = self._word_matches(terms, by_path)
        if explain is not None:
            explain["matches"] = len(matches)
        return matches

    def _word_matches(
        self, terms: Sequence[str], by_path: Dict[str, sqlite3.Row]
    ) -> List[Tuple[str, int, str]]:
        if not terms:
            return []
        folded = [text.fold(term) for term in terms]
        out: List[Tuple[str, int, str]] = []
        for path, _score in self.bm25(terms):
            row = by_path.get(path)
            if row is None:
                continue
            evidence = _evidence(row, folded)
            if evidence:
                out.append(evidence)
        return out

    def _fuse(
        self,
        terms: Sequence[str],
        by_path: Dict[str, sqlite3.Row],
        semantic_names: Sequence[str],
    ) -> List[Tuple[str, int, str]]:
        """Reciprocal Rank Fusion of three ranked lists.

        BM25 scores, keyword counts and cosine similarities live on different,
        unbounded scales: normalising them needed magic weights (8.0/1.5,
        3.0/(r+1), 20.0/(r+1)) that had to be retuned per corpus. RRF only
        uses ranks, so each list contributes ``weight / (k + rank)`` with k=60.
        """
        folded = [text.fold(term) for term in terms]
        keyword = self.keyword_score(terms)
        keyword_rank = sorted(keyword, key=lambda path: (-keyword[path], path))
        bm25_rank = [path for path, _score in self.bm25(terms)]
        scored = rrf(
            (bm25_rank, config.RRF_WEIGHT_BM25),
            (keyword_rank, config.RRF_WEIGHT_KEYWORD),
            (list(semantic_names), config.RRF_WEIGHT_SEMANTIC),
        )
        # OKF trust is a documented signal, not a tuning weight: a
        # human-reviewed note wins a tie against an unverified one.
        for path in scored:
            row = by_path.get(path)
            if row is not None:
                scored[path] *= config.TRUST_BOOST.get(row["trust"] or "", 1.0)
        out: List[Tuple[str, int, str]] = []
        for path in sorted(scored, key=lambda key: (-scored[key], key)):
            row = by_path.get(path)
            if row is None:
                continue
            evidence = _evidence(row, folded)
            if evidence:
                out.append(evidence)
        return out


def rrf(*lists: Tuple[Sequence[str], float]) -> Dict[str, float]:
    """Fuse ranked lists with ``weight / (k + rank)``, 1-based ranks."""
    fused: Dict[str, float] = {}
    for names, weight in lists:
        if not weight:
            continue
        for rank, name in enumerate(names[: config.RRF_POOL], 1):
            fused[name] = fused.get(name, 0.0) + weight / (config.RRF_K + rank)
    return fused


def _evidence(row: sqlite3.Row, folded_terms: Sequence[str]) -> Optional[Tuple[str, int, str]]:
    """The first line of the body that carries a term, with its file line number."""
    if not folded_terms:
        return None
    body = row["body"] or ""
    start = row["body_start"] or 0
    for index, line in enumerate(body.split("\n"), 1):
        folded = text.fold(line)
        if any(term in folded for term in folded_terms):
            return (row["path"], start + index, text.short(line, config.LINE_LIMIT))
    for index, line in enumerate(body.split("\n"), 1):
        if line.strip():
            return (row["path"], start + index, text.short(line, config.LINE_LIMIT))
    return None


def _trigger_phrases(raw: str) -> List[str]:
    """``deepseek|max_tokens`` -> literals. No regex is ever compiled."""
    return [part.strip().casefold() for part in raw.split("|") if part.strip()]


def _matches(phrase: str, needle: str) -> bool:
    """Case-insensitive literal substring match: linear, cannot backtrack."""
    return bool(phrase) and phrase in needle
