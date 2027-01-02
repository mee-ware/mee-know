"""The side commands: conflicts, review, pagine, log, ingest, link."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import config, frontmatter, state, text
from .index import Index
from .sources import digest, resolve_source, root_for

CONTRAST_MARKERS = (
    "non piu", "non più", "invece", "al posto di", "sostituit", "superat", "superseded",
    "cambiato", "cambia", "da ora", "da adesso", "no longer", "instead of", "replaced",
    "switched", "changed to", "never again",
)


# --- conflicts ---------------------------------------------------------------

def conflict_candidates(
    index: Index, path: Path, limit: int = 5
) -> Tuple[List[Dict[str, Any]], List[str]]:
    raw = frontmatter.read_text(path)
    meta, body = frontmatter.split(raw)
    rel = (path.relative_to(config.BASE).as_posix()
           if config.BASE in path.parents else path.as_posix())
    head = " ".join(
        str(value) for value in (
            meta.get("name"), meta.get("title"), meta.get("description"), frontmatter.first_heading(body)
        ) if value
    )
    query = (head + "\n" + body[:3000]).strip()
    terms = text.terms(query, limit=16)
    scores: Dict[str, float] = {}
    if terms:
        for rank, (name, _score) in enumerate(index.bm25(terms)):
            if name == rel:
                continue
            scores[name] = scores.get(name, 0.0) + 10.0 / (rank + 1)
    if config.BACKEND in ("semantic", "auto"):
        names = index.semantic(query[:2000], [row for row in index.live_rows()])
        for rank, name in enumerate(names or []):
            if name == rel:
                continue
            scores[name] = scores.get(name, 0.0) + 20.0 / (rank + 1)
    rows = {row["path"]: row for row in index.rows()}
    out: List[Dict[str, Any]] = []
    for name, _score in sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:limit]:
        row = rows.get(name)
        if row is None:
            continue
        folded = set(re.findall(r"[a-z0-9]+", text.fold(row["body"] or "")))
        shared = [term for term in terms if text.fold(term) in folded][:5]
        out.append({
            "path": name,
            "name": row["title"] or Path(name).stem,
            "description": row["description"] or "",
            "shared": shared,
        })
    markers = [word for word in CONTRAST_MARKERS if word in body.casefold()]
    return out, markers[:4]


def conflict_block(rel: str, candidates: Sequence[Dict[str, Any]], markers: Sequence[str]) -> str:
    lines = ["simili a {}".format(rel)]
    if not candidates:
        lines.append("  nessuna nota simile")
        return "\n".join(lines)
    for candidate in candidates:
        description = candidate["description"]
        shared = ", ".join(candidate["shared"])
        line = "  - {}: {}".format(candidate["path"], candidate["name"])
        if description:
            line += " ({})".format(description)
        if shared:
            line += " [parole comuni: {}]".format(shared)
        lines.append(line)
    lines.append("  Se una di queste dice il contrario, la nota nuova si scrive per prima e nella")
    lines.append("  stessa modifica la vecchia si segna superseded con data e rimando; poi la ricerca la salta.")
    if markers:
        lines.append("  La nota contiene parole di cambio ({}): controlla le note qui sopra.".format(
            ", ".join(markers)))
    return "\n".join(lines)


def conflicts(index: Index, files: Sequence[str], limit: int, only_all: bool) -> List[Dict[str, Any]]:
    reports: List[Dict[str, Any]] = []
    if files:
        for name in files:
            path = Path(name).expanduser().resolve()
            if not path.is_file() or path.suffix.lower() != ".md":
                continue
            candidates, markers = conflict_candidates(index, path, limit)
            reports.append({"note": name, "similar": candidates, "markers": markers})
        return reports
    seen_file = config.STATE_DIR / "conflicts-seen.json"
    try:
        seen = json.loads(seen_file.read_text(encoding="utf-8"))
        if not isinstance(seen, dict):
            seen = {}
    except (OSError, ValueError):
        seen = {}
    first_run = not seen_file.exists()
    current: Dict[str, float] = {}
    for row in index.rows():
        path = config.BASE / row["path"]
        try:
            mtime = os.stat(str(path)).st_mtime
        except OSError:
            continue
        current[row["path"]] = mtime
        if not only_all and seen.get(row["path"]) == mtime:
            continue
        candidates, markers = conflict_candidates(index, path, limit)
        if candidates or only_all:
            reports.append({"note": row["path"], "similar": candidates, "markers": markers})
    state.atomic_write_text(seen_file, json.dumps(current, ensure_ascii=False))
    if first_run and not only_all:
        return []
    return reports


# --- review ------------------------------------------------------------------

def review_file() -> Path:
    return config.STATE_DIR / "review.json"


def review_at() -> float:
    try:
        return float(json.loads(review_file().read_text(encoding="utf-8")).get("at", 0))
    except (OSError, ValueError):
        return 0.0


def review_notes() -> List[Tuple[str, str, str]]:
    last = review_at()
    out: List[Tuple[str, str, str]] = []
    for path in sorted(config.BASE.rglob("*.md")) if config.BASE.is_dir() else []:
        if path.name.lower() in config.OKF_RESERVED and path.parent == config.BASE:
            continue
        if any(part.startswith(".") or part in config.SKIP_DIRS
               for part in path.relative_to(config.BASE).parts[:-1]):
            continue  # .obsidian/, .trash/, .mee-log/ are not notes
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if mtime <= last:
            continue
        raw = frontmatter.read_text(path)
        meta, body = frontmatter.split(raw)
        out.append((
            path.relative_to(config.BASE).as_posix(),
            time.strftime("%d/%m", time.localtime(mtime)),
            frontmatter.title_of(meta, body, path.stem),
        ))
    return out


def confirm_review(count: int) -> str:
    return state.atomic_write_text(
        review_file(), json.dumps({"at": time.time(), "confirmed": count})
    )


# --- pagine ------------------------------------------------------------------

def build_page(index: Index, area: str, limit: int = 60) -> str:
    lines = ["# Pagina {}".format(area), "Generated: {}".format(time.strftime("%d/%m %H:%M")), ""]
    shown = 0
    for row in index.live_rows():
        if area != "." and not row["path"].startswith(area + "/"):
            continue
        description = row["description"] or ""
        line = "- {} \u00b7 {}".format(row["path"], row["title"] or Path(row["path"]).stem)
        if description:
            line += " \u2014 {}".format(description)
        lines.append(line)
        shown += 1
        if shown >= limit:
            break
    return "\n".join(lines)


def pagine(index: Index, area: Optional[str]) -> List[str]:
    areas = [area] if area else index.areas()
    pages: List[str] = []
    folder = config.STATE_DIR / "pagine"
    if not areas:
        return []
    newest = max(
        [float(os.stat(str(config.BASE / row["path"])).st_mtime)
         for row in index.rows() if (config.BASE / row["path"]).exists()] or [0.0]
    )
    for name in areas:
        target = folder / "{}.md".format(name)
        try:
            if target.exists() and target.stat().st_mtime >= newest:
                pages.append(target.read_text(encoding="utf-8"))
                continue
        except OSError:
            pass
        page = build_page(index, name)
        state.atomic_write_text(target, page)
        pages.append(page)
    return pages


# --- log ---------------------------------------------------------------------

def log_file() -> Path:
    return config.log_dir() / "log.md"


def append_log(message: str) -> str:
    path = log_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text("# Log\n\n", encoding="utf-8")
        stamp = time.strftime("%Y-%m-%d %H:%M")
        with path.open("a", encoding="utf-8") as handle:
            handle.write("## [{}] {}\n".format(stamp, message.strip()))
        return ""
    except OSError as exc:
        return str(exc)


def recent_log(lines: int) -> List[str]:
    path = log_file()
    if not path.exists():
        return []
    content = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return content[-max(1, lines):]


# --- link --------------------------------------------------------------------

def bind_source(note_path: Path, raw_source: str) -> Tuple[str, str]:
    """Write source, source_hash and (when used) source_root into the note.

    The root is recorded so the check resolves the same file later, even if the
    environment differs between the shell that ran ``link`` and the agent that
    runs the hooks.
    """
    if not note_path.is_file():
        return "note not found: {}".format(note_path), ""
    raw = frontmatter.read_text(note_path)
    meta, _body = frontmatter.split(raw)
    candidate = resolve_source(raw_source, {}, note_path)
    if candidate is None:
        return "empty source", ""
    value = digest(candidate)
    if not value:
        return (
            "source file not found, or not a regular file: {}".format(raw_source),
            "",
        )
    updates = {"source": raw_source.strip(), "source_hash": value}
    root = root_for(raw_source, note_path)
    if root:
        updates["source_root"] = root
    updated = frontmatter.set_fields(raw, updates, drop=("source", "source_hash", "source_root"))
    error = state.atomic_write_text(note_path, updated)
    if error:
        return "cannot write the note ({})".format(error), ""
    return "", value


# --- ingest ------------------------------------------------------------------

INGEST_PROMPT = (
    "Sei un agente che aggiorna una knowledge base di note markdown in italiano. "
    "Leggi la fonte qui sotto e scrivi 2 o 3 note brevi.\n\n"
    "Formato di OGNI nota:\n---\nname: <nome-corto-con-trattini>\ndescription: \"<una riga>\"\n"
    "metadata:\n  node_type: memory\naliases: [<3 sinonimi>]\n---\n\n# <titolo>\n"
    "<5-8 righe con i fatti della fonte e i collegamenti [[nome-altra-nota]]>\n\n"
    "Regole: una idea per nota; cita la fonte; collega le note tra loro con [[nome]]; "
    "non inventare; niente trattini lunghi. Rispondi SOLO con le note, ognuna preceduta "
    "da una riga \"=== FILE: nome.md ===\". Fonte:\n\n"
)


def ingest(source_file: Path, area: Optional[str]) -> Tuple[str, List[str]]:
    url = config.env("MEE_KNOW_CHAT_URL")
    model = config.env("MEE_KNOW_CHAT_MODEL")
    if not url or not model:
        return (
            "ingest is off: set MEE_KNOW_CHAT_URL and MEE_KNOW_CHAT_MODEL to a "
            "local OpenAI-compatible endpoint",
            [],
        )
    if not source_file.is_file():
        return "source not found: {}".format(source_file), []
    source = source_file.read_text(encoding="utf-8", errors="replace")
    body: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": INGEST_PROMPT + source}],
        "temperature": 0.2,
        "max_tokens": config.env_int("MEE_KNOW_CHAT_MAX_TOKENS", 3000, minimum=1),
    }
    if config.env("MEE_KNOW_CHAT_NO_THINK").lower() in ("1", "true", "yes", "on"):
        body["chat_template_kwargs"] = {"enable_thinking": False}
    headers = {"Content-Type": "application/json"}
    key = config.env("MEE_KNOW_CHAT_KEY")
    if key:
        headers["Authorization"] = "Bearer {}".format(key)
    request = urllib.request.Request(url, json.dumps(body).encode("utf-8"), headers)
    try:
        with urllib.request.urlopen(
            request, timeout=config.env_int("MEE_KNOW_CHAT_TIMEOUT", 300, minimum=1)
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload["choices"][0]["message"].get("content") or ""
    except Exception as exc:  # noqa: BLE001 - reported, never raised
        return "ingest failed: {}".format(exc), []
    blocks = re.findall(r"=== FILE: ([^\n=]+?) ===\n(.*?)(?=\n=== FILE: |\Z)", content, re.S)
    if not blocks:
        return "ingest failed: the model answer has no === FILE: ... === blocks", []
    outdir = config.BASE / area if area else config.BASE
    outdir.mkdir(parents=True, exist_ok=True)
    written: List[str] = []
    for raw_name, raw_body in blocks:
        stem = text.slug(Path(raw_name.strip()).stem) or "nota"
        body_text = raw_body.strip() + "\n"
        if body_text.startswith("---") and "\nname:" in body_text:
            body_text = re.sub(r"\nname:[^\n]*", "\nname: {}".format(stem), body_text, count=1)
        target = outdir / "{}.md".format(stem)
        if target.exists():
            continue
        target.write_text(body_text, encoding="utf-8")
        written.append(target.relative_to(config.BASE).as_posix())
    return "", written
