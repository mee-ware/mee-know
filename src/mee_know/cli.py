"""Command line: parse, dispatch, and never block the agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, List, Optional

from . import __version__, briefing, config, engine, extras, lint, okf, state
from .index import Index


def _json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _session(args: argparse.Namespace) -> str:
    return state.session_name(getattr(args, "session", None))


# --- commands ----------------------------------------------------------------

def cmd_context(args: argparse.Namespace) -> int:
    """Never blocks, always exits 0: an agent must not hang on the knowledge base."""
    question = " ".join(args.question).strip() or sys.stdin.read().strip()
    session = _session(args)
    if not question:
        return 0
    try:
        result = engine.build(question, session, explain=args.explain)
    except Exception as exc:  # noqa: BLE001 - never block an agent
        print("mee-know: cannot build context ({})".format(exc), file=sys.stderr)
        if args.json:
            _json({"decision": "error", "area": "general", "block": "", "error": str(exc)})
        return 0

    counters = result.get("counters") or {}
    if config.DEBUG or args.explain:
        if counters.get("superseded"):
            print("mee-know: {} superseded note(s) excluded".format(
                len(counters["superseded"])), file=sys.stderr)
        if counters.get("stale"):
            print("mee-know: {} stale-source note(s) excluded".format(
                len(counters["stale"])), file=sys.stderr)
    if args.explain:
        payload = dict(result.get("explain") or {})
        payload.update(counters)
        print("mee-know: explain " + json.dumps(payload, ensure_ascii=False), file=sys.stderr)

    if args.json:
        payload: dict = {
            "decision": result["decision"],
            "area": result["area"],
            "block": result["block"],
        }
        if result["decision"] == "search":
            payload["results"] = [
                {"path": path, "line": number, "text": line}
                for path, number, line in result["results"]
            ]
        _json(payload)
    else:
        sys.stdout.write(result["block"])
        if not result["block"].endswith("\n"):
            sys.stdout.write("\n")
    if result["decision"] == "reuse":
        print(
            "mee-know: area and folder unchanged, block reused from {}".format(
                state.block_path(session)),
            file=sys.stderr,
        )
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    query = " ".join(args.query).strip()
    if not query:
        print("mee-know: empty query", file=sys.stderr)
        return 2
    try:
        matches = engine.search(query)
    except Exception as exc:  # noqa: BLE001
        print("mee-know: cannot search ({})".format(exc), file=sys.stderr)
        matches = []
    for path, number, line in matches[: config.MAX_SEARCH_LINES]:
        print("{}:{}: {}".format(path, number, line))
    if not matches:
        print('mee-know: no matches for "{}"'.format(query))
    elif len(matches) > config.MAX_SEARCH_LINES:
        print("... {} more lines not shown (max {})".format(
            len(matches) - config.MAX_SEARCH_LINES, config.MAX_SEARCH_LINES), file=sys.stderr)
    state.set_gate(_session(args), "ready")
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    session = _session(args)
    if state.gate_state(session) == "ready":
        return 0
    tool = " {}".format(args.tool) if args.tool else ""
    print(
        "mee-know: knowledge base not searched in this session. "
        'Run `mee-know search "two or three words about the task"` first, then retry'
        "{}. State: {}".format(tool, state.gate_path(session)),
        file=sys.stderr,
    )
    return 2


def cmd_prompt(args: argparse.Namespace) -> int:
    state.set_gate(_session(args), "pending")
    return 0


def cmd_mark(args: argparse.Namespace) -> int:
    state.set_gate(_session(args), "ready")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    session = _session(args)
    summary = engine.memory_summary()
    cached = state.read_block(session)
    memory = "{} - {} notes".format(config.BASE, summary["notes"]) if config.BASE.exists() \
        else "{} - missing".format(config.BASE)
    status = "{} - present".format(config.STATUS_FILE) if config.STATUS_FILE.exists() \
        else "{} - optional, missing".format(config.STATUS_FILE)
    print("mee-know {} (backend {})".format(__version__, config.BACKEND))
    print("memory:  {}".format(memory))
    print("areas:   {}".format(", ".join(summary["areas"]) or "-"))
    print("status:  {}".format(status))
    print("state:   {}".format(config.STATE_DIR))
    print("index:   {} notes, {} superseded".format(summary["notes"], summary["superseded"]))
    print("session {}: {}".format(
        session,
        "searched (gate open)" if state.gate_state(session) == "ready"
        else "not searched (gate closed)"))
    if cached:
        print("last block: area {} - stamp {} - {}".format(
            cached.get("area", "?"), cached.get("stamp", "?"), state.block_path(session)))
    else:
        print("last block: none ({})".format(state.block_path(session)))
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    changed = extras.review_notes()
    if args.ok:
        error = extras.confirm_review(len(changed))
        if error:
            print("mee-know: cannot save the review ({})".format(error), file=sys.stderr)
            return 0
        print("confirmed {} notes ({})".format(len(changed), _now()))
        return 0
    if not changed:
        print("nothing new since the last review" if extras.review_at() else "no notes to review")
        return 0
    for rel, date, title in changed:
        print("{}  {}  {}".format(rel, date, title))
    print("{} notes changed since last review. Run 'mee-know review --ok' to confirm them."
          .format(len(changed)))
    return 0


def _now() -> str:
    import time
    return time.strftime("%d/%m %H:%M")


def cmd_pagine(args: argparse.Namespace) -> int:
    index = Index(state.connect())
    index.refresh()
    pages = extras.pagine(index, args.area)
    if not pages:
        print("mee-know: no areas found", file=sys.stderr)
        return 0
    print("\n\n".join(pages))
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    result = lint.report()
    failing = lint.has_errors(result)
    if args.json:
        _json(result)
        return 1 if failing else 0
    limit = max(1, args.limit)

    def section(title: str, items: List[str]) -> None:
        print("{}: {}".format(title, len(items)))
        for item in items[:limit]:
            print("  {}".format(item))
        if len(items) > limit:
            print("  ... and {} more".format(len(items) - limit))

    print("notes: {}".format(result["notes"]))
    section("broken links", result["broken_links"])
    section("ambiguous links", result["ambiguous_links"])
    section("missing name/title or description", result["missing_frontmatter"])
    section("stale sources", result["stale_sources"])
    section("unverifiable sources", result["unverifiable_sources"])
    section("trigger warnings", result["trigger_warnings"])
    section("OKF warnings (informational)", result.get("okf_issues", []))
    links = ["{} <- {}".format(stem, ", ".join(sources))
             for stem, sources in sorted(result.get("backlinks", {}).items()) if sources]
    section("backlinks (notes linking to a note)", links)
    section("duplicate names", ["{}".format(", ".join(item)) for item in result["duplicate_names"]])
    print("orphan notes (no incoming [[links]]): {}".format(len(result["orphans"])))
    for item in result["orphans"][:limit]:
        print("  {}".format(item))
    if len(result["orphans"]) > limit:
        print("  ... and {} more".format(len(result["orphans"]) - limit))
    return 1 if failing else 0


def cmd_log(args: argparse.Namespace) -> int:
    message = " ".join(args.message).strip()
    if message:
        error = extras.append_log(message)
        if error:
            print("mee-know: cannot write the log ({})".format(error), file=sys.stderr)
            return 1
        print("logged: {}".format(message))
        return 0
    lines = extras.recent_log(args.lines)
    print("\n".join(lines) if lines else "no log yet")
    return 0


def cmd_conflicts(args: argparse.Namespace) -> int:
    index = Index(state.connect())
    index.refresh()
    limit = max(1, args.limit)
    reports = extras.conflicts(index, args.files, limit, only_all=args.all)
    if args.json:
        _json(reports)
        return 0
    for report in reports:
        print(extras.conflict_block(report["note"], report["similar"], report["markers"]))
    return 0


def cmd_link(args: argparse.Namespace) -> int:
    error, value = extras.bind_source(Path(args.note).expanduser(), args.source)
    if error:
        print("mee-know: {}".format(error), file=sys.stderr)
        return 2
    print("mee-know: {} follows {} (sha256 {})".format(
        Path(args.note).name, args.source, value[:12]))
    return 0


def cmd_briefing(args: argparse.Namespace) -> int:
    """Write a bounded, marked briefing into an agent instructions file."""
    index = Index(state.connect())
    index.refresh()
    if not args.write:
        sys.stdout.write(briefing.build(index))
        sys.stdout.write("\n")
        return 0
    path = Path(args.file).expanduser()
    result = briefing.write(path, index)
    if args.json:
        _json(result)
    elif result.get("error"):
        print("mee-know: cannot write briefing ({})".format(result["error"]), file=sys.stderr)
    else:
        print("briefing {} -> {} ({} bytes)".format(
            "updated" if result["changed"] else "unchanged", result["file"], result["bytes"]))
    return 1 if result.get("error") else 0


def cmd_related(args: argparse.Namespace) -> int:
    """Obsidian-style related notes, from cached vectors or word overlap."""
    index = Index(state.connect())
    index.refresh()
    rows = index.related(args.note, args.limit)
    if args.json:
        _json(rows)
    elif not rows:
        print('mee-know: no related notes for "{}"'.format(args.note))
    else:
        for row in rows:
            print("{}  {:.3f}  {}  [{}]".format(
                row["path"], row["score"], row["title"], row["mode"]))
    return 0


def cmd_okf(args: argparse.Namespace) -> int:
    """Preview (or write) the OKF v0.2 catalog and its event-log entry."""
    index = Index(state.connect())
    stats = index.refresh()
    if not args.write:
        entry = okf.log_entry(index, stats.stamp)
        if args.json:
            _json({"catalog": okf.catalog(index, stats.stamp), "entry": entry})
        else:
            sys.stdout.write(okf.catalog(index, stats.stamp))
            print("\n" + entry, file=sys.stderr)
        return 0
    result = okf.write(index, stats.stamp)
    if args.json:
        _json(result)
    elif result.get("error"):
        print("mee-know: cannot write OKF catalog ({})".format(result["error"]), file=sys.stderr)
    else:
        print("written: {} ({} notes)".format(result["index"], result["notes"]))
        print("logged: {}".format(result["log"]))
    return 1 if result.get("error") else 0


def cmd_ingest(args: argparse.Namespace) -> int:
    error, written = extras.ingest(Path(args.file).expanduser(), args.area)
    if error:
        print(error)
        return 1
    if written:
        extras.append_log("ingest " + ", ".join(written))
        print("written: " + ", ".join(written))
        print("run 'mee-know lint' to check links and orphans")
    return 0


# --- parser ------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mee-know",
        description="Proactive, local, grep-and-BM25 knowledge base for coding agents.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Credits: " + __import__("mee_know").CREDITS_LINE,
    )
    parser.add_argument("-V", "--version", action="version", version="mee-know {}".format(__version__))
    sub = parser.add_subparsers(dest="command", required=True)

    context = sub.add_parser("context", help="print door + status + results (never blocks)")
    context.add_argument("question", nargs="*", help="the question; stdin is used when empty")
    context.add_argument("--json", action="store_true", help="print one JSON object")
    context.add_argument("--explain", action="store_true",
                         help="print why the block looks like this, as JSON on stderr")
    context.add_argument("--session", default=None)
    context.set_defaults(func=cmd_context)

    search = sub.add_parser("search", help="search the notes and open the gate")
    search.add_argument("query", nargs="+")
    search.add_argument("--session", default=None)
    search.set_defaults(func=cmd_search)

    gate = sub.add_parser("gate", help="exit 2 until the session has searched")
    gate.add_argument("--session", default=None)
    gate.add_argument("--tool", default=None)
    gate.set_defaults(func=cmd_gate)

    prompt = sub.add_parser("prompt", help="reset the gate for a new user message")
    prompt.add_argument("--session", default=None)
    prompt.set_defaults(func=cmd_prompt)

    mark = sub.add_parser("mark", help="mark the session as searched")
    mark.add_argument("--session", default=None)
    mark.set_defaults(func=cmd_mark)

    review = sub.add_parser("review", help="list notes changed since your last review")
    review.add_argument("--ok", action="store_true")
    review.set_defaults(func=cmd_review)

    status = sub.add_parser("status", help="print memory, status file and gate state")
    status.add_argument("--session", default=None)
    status.set_defaults(func=cmd_status)

    pagine = sub.add_parser("pagine", help="print the static page of an area")
    pagine.add_argument("area", nargs="?", default=None)
    pagine.set_defaults(func=cmd_pagine)

    lint_parser = sub.add_parser("lint", help="check links, frontmatter, duplicates and sources")
    lint_parser.add_argument("--json", action="store_true")
    lint_parser.add_argument("--limit", type=int, default=20)
    lint_parser.set_defaults(func=cmd_lint)

    log = sub.add_parser("log", help="append a dated line, or show the last ones")
    log.add_argument("message", nargs="*")
    log.add_argument("--lines", type=int, default=20)
    log.set_defaults(func=cmd_log)

    conflicts = sub.add_parser("conflicts", help="show similar notes, to catch contradictions")
    conflicts.add_argument("files", nargs="*")
    conflicts.add_argument("--recent", action="store_true",
                           help="explicit alias for the default: notes changed since the last check")
    conflicts.add_argument("--all", action="store_true", help="check every note now")
    conflicts.add_argument("--limit", type=int, default=5)
    conflicts.add_argument("--json", action="store_true")
    conflicts.set_defaults(func=cmd_conflicts)

    link = sub.add_parser("link", help="record the file a note describes and its sha256")
    link.add_argument("note")
    link.add_argument("source")
    link.set_defaults(func=cmd_link)

    briefing_parser = sub.add_parser(
        "briefing", help="write a bounded briefing into AGENTS.md / CLAUDE.md")
    briefing_parser.add_argument("--file", default="AGENTS.md",
                                 help="instructions file (default: AGENTS.md)")
    briefing_parser.add_argument("--write", action="store_true",
                                 help="write instead of printing to stdout")
    briefing_parser.add_argument("--json", action="store_true")
    briefing_parser.set_defaults(func=cmd_briefing)

    related = sub.add_parser(
        "related", help="Obsidian-style related notes (cached vectors or word overlap)")
    related.add_argument("note", help="note path or unique file name")
    related.add_argument("--limit", type=int, default=5)
    related.add_argument("--json", action="store_true")
    related.set_defaults(func=cmd_related)

    okf_parser = sub.add_parser(
        "okf", help="preview or write the OKF v0.2 index.md catalog and log.md entry")
    okf_parser.add_argument("--write", action="store_true",
                            help="write the reserved files into MEE_KNOW_DIR")
    okf_parser.add_argument("--json", action="store_true")
    okf_parser.set_defaults(func=cmd_okf)

    ingest = sub.add_parser("ingest", help="optional: turn a source file into notes")
    ingest.add_argument("file")
    ingest.add_argument("--area", default=None)
    ingest.set_defaults(func=cmd_ingest)
    return parser


def _utf8_streams() -> None:
    """Windows consoles default to cp1252, which cannot encode the em dash in the
    door header: without this the block is empty on a default Windows install."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv: Optional[List[str]] = None) -> int:
    _utf8_streams()
    argv = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except BrokenPipeError:
        return 0
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
