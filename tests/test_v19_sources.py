#!/usr/bin/env python3
"""Tests for ``source:`` handling: stat first, one resolution, one hash per change.

The v1.8 defects these cover:

* a FIFO (or a device, or a directory) listed as a source made ``context`` and
  ``lint`` hang until the timeout, because the digest opened it for reading;
* a 20 MB source was hashed 15 times in one message;
* a relative source was resolved against ``MEE_KNOW_SOURCE_ROOT`` when linking
  and against the note's folder when checking, so ``link`` produced a note that
  was immediately stale.

Run from the repository root: python3 -m unittest -v tests.test_v19_sources
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

PY = support.PY
ROOT = support.ROOT

SPEC_RC = "---\nname: spec\ndescription: the spec\ntitle: Spec\nsource: {src}\nsource_hash: {sha}\n---\n\n# Spec\n\nrows and deposits\n"


class SourceTest(support.Case):
    def spec(self, relative: str = "specs/api.md") -> pathlib.Path:
        path = self.base / "machine" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("api spec, version one\n", encoding="utf-8")
        return path

    def note_for(self, source_text: str, digest: str = "") -> pathlib.Path:
        body = SPEC_RC.format(src=source_text, sha=digest)
        return self.write("booking/spec-note.md", body)

    def sha(self, path: pathlib.Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    # -- regular files, the normal case ---------------------------------

    def test_missing_source_makes_the_note_stale(self) -> None:
        self.note_for("nowhere/at/all.md", "0" * 64)
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(len(data["stale_sources"]), 1, data["stale_sources"])

    def test_matching_hash_is_fresh(self) -> None:
        spec = self.spec()
        self.note_for(str(spec), self.sha(spec))
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(data["stale_sources"], [], data["stale_sources"])

    # -- relative sources: bind and check must agree ---------------------

    def test_source_root_is_recorded_and_honoured_later(self) -> None:
        spec = self.spec()
        root = str(self.base / "machine")
        note = self.note_for("specs/api.md")
        linked = self.run_cli("link", str(note), "specs/api.md",
                              env_extra={"MEE_KNOW_SOURCE_ROOT": root})
        self.assertEqual(linked.returncode, 0, self.both(linked))
        text = note.read_text(encoding="utf-8")
        self.assertIn("source_hash: {}".format(self.sha(spec)), text)
        self.assertIn("source_root: {}".format(root), text)
        # The check runs in a shell WITHOUT the variable: the recorded root wins.
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(data["stale_sources"], [],
                         "link and check resolved differently: {}".format(data["stale_sources"]))
        self.assertEqual(data["unverifiable_sources"], [], data["unverifiable_sources"])

    def test_source_next_to_the_note_resolves_without_a_root(self) -> None:
        spec = self.base / "memory" / "src" / "inline.md"
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text("inline spec\n", encoding="utf-8")
        note = self.note_for("../src/inline.md", self.sha(spec))
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(data["stale_sources"], [], data["stale_sources"])
        self.assertTrue(note.exists())

    # -- special files: stat first, never open ---------------------------

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFOs are POSIX only")
    def test_a_fifo_source_never_hangs_context_or_lint(self) -> None:
        fifo_dir = self.base / "pipes"
        fifo_dir.mkdir()
        fifo = fifo_dir / "stream"
        os.mkfifo(str(fifo))
        self.note_for(str(fifo), "0" * 64)

        started = time.monotonic()
        result = self.run_cli("context", "spec rows", timeout=60)
        elapsed = time.monotonic() - started
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertLess(elapsed, 15.0, "a FIFO source blocked the block for {:.1f}s".format(elapsed))

        started = time.monotonic()
        lint = self.run_cli("lint", "--json", timeout=60)
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 20.0, "a FIFO source blocked the lint for {:.1f}s".format(elapsed))
        data = json.loads(lint.stdout)
        self.assertTrue(data["unverifiable_sources"], data)
        self.assertIn("not a regular file", data["unverifiable_sources"][0])
        self.assertEqual(data["stale_sources"], [], "an unreadable source is not a stale one")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFOs are POSIX only")
    def test_link_refuses_a_fifo_without_opening_it(self) -> None:
        fifo_dir = self.base / "pipes2"
        fifo_dir.mkdir()
        fifo = fifo_dir / "stream"
        os.mkfifo(str(fifo))
        note = self.note_for("")
        started = time.monotonic()
        result = self.run_cli("link", str(note), str(fifo), timeout=60)
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 15.0)
        self.assertNotEqual(result.returncode, 0, "link hashed a FIFO")
        self.assertIn("not a regular file", result.stderr)

    def test_a_directory_source_is_unverifiable_not_stale(self) -> None:
        folder = self.base / "machine" / "folder"
        folder.mkdir(parents=True)
        self.note_for(str(folder), "0" * 64)
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertTrue(data["unverifiable_sources"], data)
        self.assertEqual(data["stale_sources"], [], data["stale_sources"])

    def test_a_source_larger_than_the_limit_is_never_read(self) -> None:
        big = self.base / "machine" / "big.bin"
        big.parent.mkdir(parents=True, exist_ok=True)
        with open(str(big), "wb") as handle:
            handle.truncate(40 * 1024 * 1024)   # sparse: costs no disk
        self.note_for(str(big), "1" * 64)
        started = time.monotonic()
        result = self.run_cli("context", "spec rows", timeout=60)
        elapsed = time.monotonic() - started
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertLess(elapsed, 15.0)
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertTrue(any("too large" in item for item in data["unverifiable_sources"]),
                        data["unverifiable_sources"])


COUNT_HASHES = r"""
import json, sys
sys.path.insert(0, {src!r})
import mee_know.sources as sources
from mee_know import state
import mee_know.index as index_module

calls = {{"n": 0}}
real = sources.digest


def counted(path):
    calls["n"] += 1
    return real(path)


def build():
    # one full pass: index the notes, then verify the sources that follow a file
    index = index_module.Index(state.connect())
    index.refresh()
    index.live_rows()
    return calls["n"]


sources.digest = counted
first = build()
if {touch}:
    with open({spec!r}, "a") as handle:
        handle.write("version two\n")
second = build() - first
print(json.dumps({{"first": first, "second": second}}))
"""


class DigestCacheTest(support.Case):
    """mtime + size decide whether a source is read again."""

    def setUp(self) -> None:
        super().setUp()
        self.spec_file = self.base / "machine" / "spec.md"
        self.spec_file.parent.mkdir()
        self.spec_file.write_text("version one\n", encoding="utf-8")
        sha = hashlib.sha256(self.spec_file.read_bytes()).hexdigest()
        for number in range(5):
            self.write(
                "booking/follow{}.md".format(number),
                "---\nname: follow{n}\ndescription: follows the spec\ntitle: Follow {n}\n"
                "source: {path}\nsource_hash: {sha}\n---\n\n# Follow {n}\n\nthe spec says booking\n".format(
                    n=number, path=self.spec_file, sha=sha),
            )

    def count(self, touch: bool) -> dict:
        script = COUNT_HASHES.format(
            src=str(ROOT / "src"), spec=str(self.spec_file), touch="True" if touch else "False")
        result = subprocess.run([PY, "-c", script], capture_output=True, text=True, encoding="utf-8",
                                env=self.env, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])

    def test_one_hash_per_source_per_run_and_none_when_unchanged(self) -> None:
        data = self.count(touch=False)
        self.assertEqual(data["first"], 1,
                         "five notes following one file hashed it {} times".format(data["first"]))
        self.assertEqual(data["second"], 0,
                         "an unchanged source was hashed again: {}".format(data))

    def test_a_changed_source_is_hashed_again(self) -> None:
        data = self.count(touch=True)
        self.assertEqual(data["first"], 1, data)
        self.assertEqual(data["second"], 1, data)

    def test_the_digest_survives_a_new_process(self) -> None:
        # The cache only pays off if the row is committed: an open transaction
        # is rolled back when the command exits and the next message re-reads.
        first = self.context("the spec says booking", "--explain",
                             env_extra={"MEE_KNOW_SESSION": "p1"})
        second = self.context("the spec says booking", "--explain",
                              env_extra={"MEE_KNOW_SESSION": "p2"})
        self.assertEqual(first.returncode, 0, self.both(first))
        self.assertEqual(second.returncode, 0, self.both(second))
        self.assertEqual(self.explain(first)["sources_hashed"], 1, self.both(first))
        self.assertEqual(self.explain(second)["sources_hashed"], 0,
                         "a new process re-hashed an unchanged source: {}".format(self.both(second)))


if __name__ == "__main__":
    unittest.main()
