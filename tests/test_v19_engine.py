#!/usr/bin/env python3
"""Tests for the v1.9 engine: state, index, triggers, budget, sessions, links.

One test per defect found in the audit, named after the defect so a failure
points at the fix it belongs to.

Run from the repository root:

    python3 -m unittest -v tests.test_v19_engine
"""

from __future__ import annotations

import json
import os
import pathlib
import pickle
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

PY = support.PY
ROOT = support.ROOT


class StateTest(support.Case):
    """No pickle on disk, and a planted pickle is inert."""

    def test_state_is_json_and_sqlite_only(self) -> None:
        result = self.context()
        self.assertEqual(result.returncode, 0, self.both(result))
        files = self.state_files()
        self.assertTrue(files, "the run wrote no state at all")
        suffixes = {path.suffix for path in files}
        self.assertFalse(
            suffixes & {".pkl", ".pickle", ".npz", ".npy"},
            "pickle-shaped files in the state: {}".format(sorted(suffixes)),
        )
        self.assertTrue(any(path.name == "last-block.json" for path in files),
                        [str(path) for path in files])
        # The last-block file is plain JSON, readable without untrusted code.
        block = json.loads((self.state / "last-block.json").read_text(encoding="utf-8"))
        self.assertIn("block", block)

    def test_planted_pickle_is_never_unpickled(self) -> None:
        sentinel = self.base / "pwned"

        class Boom:
            def __reduce__(self):
                return (os.system, ("touch {}".format(sentinel),))

        payload = pickle.dumps(Boom())
        self.state.mkdir(parents=True, exist_ok=True)
        for name in ("word-index.pkl", "index.pkl", "last-block.pkl"):
            (self.state / name).write_bytes(payload)
        result = self.context()
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("entry door", result.stdout.lower())
        self.assertFalse(sentinel.exists(), "a state file was unpickled and run")
        # And the JSON layer is untouched by the junk files.
        self.assertIn("block", json.loads((self.state / "last-block.json").read_text(encoding="utf-8")))

    def test_state_writes_leave_no_temp_files(self) -> None:
        self.context("booking deposit")
        self.context("refund notice")
        leftovers = [path.name for path in self.state_files()
                     if path.name.endswith(".tmp") or ".tmp." in path.name]
        self.assertEqual(leftovers, [], "atomic writes left temp files behind")


READ_COUNTER = r"""
import json, sys
sys.path.insert(0, {src!r})
import mee_know.frontmatter as fm
from mee_know import state
import mee_know.index as index_module

calls = {{"n": 0}}
real = fm.read_text


def counted(path):
    calls["n"] += 1
    return real(path)


fm.read_text = counted
first = index_module.Index(state.connect()).refresh()
reads_first = calls["n"]
second = index_module.Index(state.connect()).refresh()
reads_second = calls["n"] - reads_first
print(json.dumps({{"parsed_first": first.parsed, "parsed_second": second.parsed,
                   "reads_first": reads_first, "reads_second": reads_second}}))
"""


class IndexTest(support.Case):
    """One pass over the notes, and none at all while mtime and size hold."""

    def test_a_note_is_read_once_then_never_again(self) -> None:
        script = READ_COUNTER.format(src=str(ROOT / "src"))
        result = subprocess.run([PY, "-c", script], capture_output=True, text=True, encoding="utf-8",
                                env=self.env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(data["parsed_first"], 3, data)
        self.assertEqual(data["reads_first"], 3, "the cold pass read a note twice: {}".format(data))
        self.assertEqual(data["parsed_second"], 0, data)
        self.assertEqual(data["reads_second"], 0, "the warm pass re-read a note: {}".format(data))

    def test_search_does_not_rewrite_the_notes(self) -> None:
        before = {path: path.stat().st_mtime_ns for path in self.memory.rglob("*.md")}
        self.run_cli("search", "booking deposit")
        after = {path: path.stat().st_mtime_ns for path in self.memory.rglob("*.md")}
        self.assertEqual(before, after, "searching touched the notes")


class TriggerTest(support.Case):
    """Triggers are literals: no backtracking, and a hard cap on what they add."""

    def _trigger_note(self, name: str, trigger: str, body: str) -> None:
        self.write(name, "---\nname: {}\ntrigger: {}\ndescription: trigger note\n---\n\n{}".format(
            pathlib.Path(name).stem, trigger, body))

    def test_regex_shaped_trigger_cannot_hang_the_cli(self) -> None:
        # The v1.8 engine compiled this with re.search and took 21.5 s;
        # 28 a's were enough. A literal match is linear whatever the note says.
        self._trigger_note("danger.md", "(a+)+$", "DANGER-BODY")
        question = "a" * 200 + " b"
        started = time.monotonic()
        result = self.run_cli("context", question, timeout=60)
        elapsed = time.monotonic() - started
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertLess(elapsed, 10.0, "a trigger made the CLI spin for {:.1f}s".format(elapsed))
        self.assertNotIn("DANGER-BODY", result.stdout, "a literal trigger matched a regex shape")

    def test_literal_trigger_matches_and_injects_the_note(self) -> None:
        self._trigger_note("deploy.md", "migrazione|deploy", "DEPLOY-CHECKLIST body text")
        result = self.run_cli("context", "how do I run the deploy?")
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("DEPLOY-CHECKLIST", result.stdout)

    def test_only_three_trigger_notes_fit_in_a_block(self) -> None:
        for number in range(5):
            self._trigger_note(
                "trig{}.md".format(number), "kaboom",
                "TRIGGER-BODY-{} ".format(number) * 40,
            )
        result = self.run_cli("context", "kaboom", env_extra={"MEE_KNOW_MAX_BYTES": "60000"})
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("TRIGGER NOTES", result.stdout)
        self.assertLessEqual(result.stdout.count("### "), 3,
                             "more than MAX_TRIGGER_NOTES notes were injected")

    def test_trigger_text_is_capped(self) -> None:
        self._trigger_note("long.md", "flood", "FLOOD " * 4000)
        result = self.run_cli("context", "flood", env_extra={"MEE_KNOW_MAX_BYTES": "60000"})
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertLess(len(result.stdout.encode("utf-8")), 20000)
        self.assertLessEqual(result.stdout.count("FLOOD"), 1600)


class FrontmatterToleranceTest(support.Case):
    """A BOM or CRLF must not cost the note its frontmatter."""

    def test_bom_note_keeps_its_frontmatter(self) -> None:
        self.write("general/bom-note.md",
                   "---\nname: bom-note\ntitle: BOM note\ndescription: written on Windows\n"
                   "status: superseded\n---\n\n# BOM note\n\nBOM-SECRET-BODY\n",
                   bom=True, crlf=True)
        result = self.context("BOM note")
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertNotIn("BOM-SECRET-BODY", result.stdout,
                         "a superseded note leaked into the block: the BOM ate its frontmatter")
        self.assertIn("BOM note", result.stdout, "the BOM note is missing from the map")
        lint = self.run_cli("lint", "--json")
        data = json.loads(lint.stdout)
        self.assertEqual(data["missing_frontmatter"], [], data["missing_frontmatter"])

    def test_bom_note_source_is_still_checked(self) -> None:
        source = self.base / "specs" / "api.md"
        source.parent.mkdir()
        source.write_text("the spec has changed since the note was written\n", encoding="utf-8")
        note = self.write(
            "general/api.md",
            "---\nname: api\ndescription: the api\ntitle: API\n"
            "source: {}\nsource_hash: 0000000000000000000000000000000000000000000000000000000000000000\n"
            "---\n\n# API\n\nthe api returns rows\n".format(source),
            bom=True, crlf=True,
        )
        lint = self.run_cli("lint", "--json")
        data = json.loads(lint.stdout)
        self.assertEqual(len(data["stale_sources"]), 1,
                         "the BOM hid the source check: {}".format(data["stale_sources"]))
        self.assertIn("api.md", data["stale_sources"][0])
        self.assertTrue(note.exists())


class BudgetTest(support.Case):
    """The cap trims the right end, and the model is told what it lost."""

    def setUp(self) -> None:
        super().setUp()
        for number in range(4):
            self.write(
                "booking/trig{}.md".format(number),
                "---\nname: trig{n}\n description: big trigger\ntrigger: deposit\n---\n\n{body}\n".format(
                    n=number, body=("TRIGGER-LINE-{n} ".format(n=number) * 60 + "\n") * 6),
            )

    def test_results_survive_a_tight_budget(self) -> None:
        result = self.context("booking deposit",
                             env_extra={"MEE_KNOW_MAX_BYTES": "3000"})
        self.assertEqual(result.returncode, 0, self.both(result))
        size = len(result.stdout.encode("utf-8"))
        self.assertLessEqual(size, 3200, "block is {} bytes, budget was 3000".format(size))
        self.assertIn("RESULTS", result.stdout,
                      "the cap kept trigger text and dropped the results")
        self.assertIn("no-availability.md", result.stdout)
        self.assertIn("left out", result.stdout,
                      "the block does not say what was left out")

    def test_cap_is_marked_and_never_cuts_a_line(self) -> None:
        result = self.context("booking deposit",
                             env_extra={"MEE_KNOW_MAX_BYTES": "1200"})
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertLessEqual(len(result.stdout.encode("utf-8")), 1400)
        self.assertIn("MEE_KNOW_MAX_BYTES", result.stdout,
                      "no marker: the model cannot tell the block was cut")
        # No half line: every line either ends the block or is whole.
        self.assertTrue(result.stdout.endswith("\n"))

    def test_json_results_are_capped_with_the_block(self) -> None:
        result = self.run_cli("context", "booking deposit", "--json",
                              env_extra={"MEE_KNOW_MAX_BYTES": "3000"})
        self.assertEqual(result.returncode, 0, self.both(result))
        data = json.loads(result.stdout)
        self.assertLessEqual(len(data["block"].encode("utf-8")), 3200)
        self.assertIn("RESULTS", data["block"])


class SessionTest(support.Case):
    """Sessions keep their own last block, so two agents stop evicting each other."""

    def test_sessions_do_not_evict_each_other(self) -> None:
        first = self.context("booking deposit", env_extra={"MEE_KNOW_SESSION": "agent-a"})
        second = self.context("refund notice", env_extra={"MEE_KNOW_SESSION": "agent-b"})
        third = self.context("booking deposit", "--explain",
                             env_extra={"MEE_KNOW_SESSION": "agent-a"})
        self.assertEqual(first.returncode, 0)
        self.assertEqual(second.returncode, 0)
        self.assertEqual(third.returncode, 0)
        self.assertTrue((self.state / "sessions" / "agent-a" / "last-block.json").is_file())
        self.assertTrue((self.state / "sessions" / "agent-b" / "last-block.json").is_file())
        explained = self.explain(third)
        self.assertEqual(explained["decision"], "reuse",
                         "agent-a lost its block to agent-b: {}".format(explained))

    def test_a_new_question_in_the_same_session_searches_again(self) -> None:
        self.context("booking deposit", env_extra={"MEE_KNOW_SESSION": "one"})
        again = self.context("refund notice", "--explain",
                             env_extra={"MEE_KNOW_SESSION": "one"})
        self.assertEqual(self.explain(again)["decision"], "search")


class ExplainTest(support.Case):
    def test_explain_says_water_the_decision_was(self) -> None:
        result = self.context("booking deposit", "--explain")
        self.assertEqual(result.returncode, 0, self.both(result))
        data = self.explain(result)
        for key in ("decision", "area", "terms", "reused", "superseded", "unverifiable",
                    "sources_stat", "sources_hashed", "refresh"):
            self.assertIn(key, data)
        self.assertEqual(data["decision"], "search")
        self.assertEqual(data["area"], "booking")

    def test_explain_is_quiet_by_default(self) -> None:
        result = self.context("booking deposit")
        self.assertNotIn("explain", result.stderr)


class LinkTest(support.Case):
    """Link resolution is unambiguous or it is an error."""

    def test_two_notes_with_one_title_make_the_link_ambiguous(self) -> None:
        body = "---\nname: {n}\ntitle: Same title\ndescription: one of two\n---\n\n# {n}\n\n{text}\n"
        self.write("booking/dup-one.md", body.format(n="dup-one", text="one"))
        self.write("general/dup-two.md", body.format(n="dup-two", text="two"))
        self.write("booking/links-here.md",
                   "---\nname: links-here\ntitle: Links here\ndescription: points at the twins\n"
                   "---\n\n# Links here\n\nsee [[Same title]]\n")
        result = self.run_cli("lint", "--json")
        data = json.loads(result.stdout)
        self.assertEqual(result.returncode, 1,
                         "an ambiguous link must fail the lint: {}".format(data))
        self.assertTrue(data["ambiguous_links"], data)
        self.assertIn("links-here", data["ambiguous_links"][0])

    def test_a_unique_title_resolves(self) -> None:
        self.write("booking/links-here.md",
                   "---\nname: links-here\ntitle: Links here\ndescription: points at refunds\n"
                   "---\n\n# Links here\n\nsee [[Refunds]]\n")
        result = self.run_cli("lint", "--json")
        data = json.loads(result.stdout)
        self.assertEqual(data["broken_links"], [], data)

    def test_path_links_resolve_before_bare_names(self) -> None:
        self.write("booking/links-here.md",
                   "---\nname: links-here\ntitle: Links here\ndescription: path link\n"
                   "---\n\n# Links here\n\nsee [[booking/no-availability]]\n")
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(data["broken_links"], [], data)

    def test_link_command_records_the_hash_and_the_root(self) -> None:
        source = self.base / "machine" / "spec.md"
        source.parent.mkdir()
        source.write_text("one\n", encoding="utf-8")
        note = self.write("booking/linked.md",
                          "---\nname: linked\ntitle: Linked\ndescription: follows a file\n---\n\n# Linked\n\nbody\n")
        result = self.run_cli("link", str(note), "spec.md",
                              env_extra={"MEE_KNOW_SOURCE_ROOT": str(self.base / "machine")})
        self.assertEqual(result.returncode, 0, self.both(result))
        text = note.read_text(encoding="utf-8")
        self.assertIn("source_hash:", text)
        self.assertIn("source_root: {}".format(self.base / "machine"), text)
        # A stale source is reported, and a fresh one is not.
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(data["stale_sources"], [], data["stale_sources"])
        source.write_text("two\n", encoding="utf-8")
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(len(data["stale_sources"]), 1, data["stale_sources"])


class DashAndStdinTest(support.Case):
    """A question that starts with a dash is a question, not a flag."""

    def test_dash_question_is_not_help_text(self) -> None:
        for question in ("--json", "-h", "--help", "-x what is this?"):
            result = self.run_cli("context", "--", question)
            self.assertEqual(result.returncode, 0, self.both(result))
            self.assertIn("entry door", result.stdout.lower(),
                          "argparse ate {!r}: {}".format(question, result.stdout[:200]))

    def test_question_on_stdin(self) -> None:
        result = subprocess.run(
            [PY, str(support.BIN), "context"], input="booking deposit\n",
            capture_output=True, text=True, encoding="utf-8", env=self.env, timeout=60, cwd=str(ROOT),
        )
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("RESULTS", result.stdout)


if __name__ == "__main__":
    unittest.main()
