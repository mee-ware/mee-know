#!/usr/bin/env python3
"""Where the expected note lands: top-1 / top-6 / top-40, per backend.

Usage:

    python3 scripts/misura-precisione.py [file.tsv] [--backend grep]

One line per test: ``question<TAB>expected-note`` (the note file name, with or
without ``.md``). An optional third column is ignored, so a notes column can be
added by hand. The default file is ``tests/fixtures/prove.tsv``, which ships
with the repository, so the numbers in the README can be reproduced exactly:

    python3 scripts/misura-precisione.py --backend grep
    python3 scripts/misura-precisione.py --backend semantic   # needs the endpoint

The script prints one row per backend and exits 0 always: it is a measurement,
not a gate.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "bin" / "mee-know"
DEFAULT_TSV = REPO / "tests" / "fixtures" / "prove.tsv"


def cases(path: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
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
        out.append((question, expected))
    return out


def ranked(question: str, backend: str) -> list[str]:
    env = dict(os.environ, MEE_KNOW_BACKEND=backend)
    result = subprocess.run(
        [sys.executable, str(CLI), "search", question],
        capture_output=True, text=True, env=env,
    )
    order: list[str] = []
    for line in (result.stdout or "").splitlines():
        if ":" not in line or line.startswith("mee-know:"):
            continue
        path = line.split(":", 1)[0].strip()
        name = Path(path).stem
        if name and name not in order:
            order.append(name)
    return order


def score(backend: str, rows: list[tuple[str, str]]) -> dict[str, int]:
    top1 = top6 = top40 = 0
    for question, expected in rows:
        order = ranked(question, backend)
        if expected in order:
            rank = order.index(expected)
            top40 += 1
            if rank < 6:
                top6 += 1
            if rank == 0:
                top1 += 1
    return {"top1": top1, "top6": top6, "top40": top40, "of": len(rows)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", default=str(DEFAULT_TSV))
    parser.add_argument("--backend", action="append", default=[],
                        choices=["grep", "auto", "semantic"])
    args = parser.parse_args(argv)
    path = Path(args.file).expanduser()
    if not path.is_file():
        print("no file: {}".format(path), file=sys.stderr)
        return 1
    rows = cases(path)
    if not rows:
        print("no cases in {}".format(path), file=sys.stderr)
        return 1
    backends = args.backend or ["grep"]
    print("cases: {} ({})".format(len(rows), path))
    print("| backend | top-1 | top-6 | top-40 | of |")
    print("| --- | --- | --- | --- | --- |")
    for backend in backends:
        result = score(backend, rows)
        print("| {} | {} | {} | {} | {} |".format(
            backend, result["top1"], result["top6"], result["top40"], result["of"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
