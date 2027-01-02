#!/usr/bin/env python3
"""Shipped P0 eval corpus: retrieval accuracy plus "don't know" traps.

Usage:

    python3 scripts/eval.py --backend grep
    python3 scripts/eval.py --backend grep --gate     # CI regression gate

One line per case in ``tests/fixtures/eval/questions.tsv``:
``question<TAB>expected-note-stem``; ``-`` marks a don't-know trap, where the
correct answer is *no matches* (the note must not be invented). The corpus is
synthetic fake data, deliberately small and fast: 24 notes, 24 paraphrased
questions, 24 traps. It is a regression corpus, not the 185-note benchmark
quoted in the README, which is a project measurement on a private corpus.

``--dir`` / ``--status`` / ``--state`` select a different corpus; the shipped
one is the default regardless of ambient MEE_KNOW_* variables, and the state
defaults to a temporary directory, so the command never writes into the user's
own index.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "bin" / "mee-know"
DEFAULT_TSV = REPO / "tests" / "fixtures" / "eval" / "questions.tsv"
DEFAULT_NOTES = REPO / "tests" / "fixtures" / "eval" / "notes"
DEFAULT_STATUS = REPO / "tests" / "fixtures" / "eval" / "STATUS.md"

#: CI gate. Every paraphrase must be findable in the first six results, and a
#: trap must never fabricate an answer. Top-1 is allowed to be imperfect on a
#: lexical backend: that is what the semantic path is for.
MIN_TOP1 = 20


def cases(path: Path) -> tuple[list[tuple[str, str]], list[str]]:
    answers: list[tuple[str, str]] = []
    traps: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        question, expected = parts[0].strip(), parts[1].strip()
        if expected.lower().endswith(".md"):
            expected = expected[:-3]
        if expected in ("", "-"):
            traps.append(question)
        else:
            answers.append((question, expected))
    return answers, traps


def ranked(question: str, backend: str, env: dict) -> list[str]:
    result = subprocess.run(
        [sys.executable, str(CLI), "search", question],
        capture_output=True, text=True, encoding="utf-8",
        env=dict(env, MEE_KNOW_BACKEND=backend), timeout=60,
    )
    order: list[str] = []
    for line in (result.stdout or "").splitlines():
        if ":" not in line or line.startswith("mee-know:"):
            continue
        name = Path(line.split(":", 1)[0].strip()).stem
        if name and name not in order:
            order.append(name)
    return order


def measure(backend: str, answers: list[tuple[str, str]], traps: list[str],
            env: dict) -> dict:
    top1 = top6 = top40 = clean = 0
    misses: list[str] = []
    for question, expected in answers:
        order = ranked(question, backend, env)
        if expected in order:
            rank = order.index(expected)
            top40 += 1
            if rank < 6:
                top6 += 1
            if rank == 0:
                top1 += 1
            else:
                misses.append("{} (rank {})".format(expected, rank + 1))
        else:
            misses.append(expected + " (absent)")
    for question in traps:
        if not ranked(question, backend, env):
            clean += 1
    return {
        "backend": backend,
        "top1": top1,
        "top6": top6,
        "top40": top40,
        "clean_traps": clean,
        "of": len(answers),
        "traps": len(traps),
        "misses": misses,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", default=str(DEFAULT_TSV))
    parser.add_argument("--backend", action="append", default=[],
                        choices=["grep", "auto", "semantic"])
    parser.add_argument("--gate", action="store_true",
                        help="exit 1 when the corpus regresses")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--dir", default=str(DEFAULT_NOTES), help="notes folder")
    parser.add_argument("--status", default=str(DEFAULT_STATUS), help="status file")
    parser.add_argument("--state", default=None, help="state directory (default: temporary)")
    args = parser.parse_args(argv)
    path = Path(args.file).expanduser()
    if not path.is_file():
        print("no file: {}".format(path), file=sys.stderr)
        return 1
    answers, traps = cases(path)
    if not answers or not traps:
        print("no answers or no traps in {}".format(path), file=sys.stderr)
        return 1
    env = dict(os.environ)
    env["MEE_KNOW_DIR"] = str(Path(args.dir).expanduser())
    env["MEE_KNOW_STATUS"] = str(Path(args.status).expanduser())
    with tempfile.TemporaryDirectory(prefix="mee-know-eval-") as tmp:
        env["MEE_KNOW_STATE"] = str(Path(args.state).expanduser()) if args.state else tmp
        results = [measure(backend, answers, traps, env)
                   for backend in (args.backend or ["grep"])]
    ok = all(
        result["top1"] >= MIN_TOP1
        and result["top6"] == result["of"]
        and result["top40"] == result["of"]
        and result["clean_traps"] == result["traps"]
        for result in results
    )
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("cases: {} ({} answers, {} traps) ({})".format(
            len(answers) + len(traps), len(answers), len(traps), path))
        print("| backend | top-1 | top-6 | top-40 | clean traps | of |")
        print("| --- | --- | --- | --- | --- | --- |")
        for result in results:
            print("| {} | {} | {} | {} | {} | {} |".format(
                result["backend"], result["top1"], result["top6"],
                result["top40"], result["clean_traps"], result["of"]))
            if result["misses"]:
                print("misses: " + ", ".join(result["misses"]))
    return 0 if (ok or not args.gate) else 1


if __name__ == "__main__":
    raise SystemExit(main())
