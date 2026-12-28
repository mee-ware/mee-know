#!/usr/bin/env python3
"""mee-know v1.0 tests.

Standard library only: unittest, tempfile, subprocess. No network: the engine
greps files, it does not call services.

Run from the repository root: python3 -m unittest -v tests.test_mee_know
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIN = ROOT / "bin" / "mee-know"
PY = sys.executable

NOTE_BOOKING = """---
title: Booking with no rows
description: what to show when a booking has no rows
aliases: [empty booking, empty state]
---

# Booking with no rows

When there is nothing, the page says what to do: no rows, one button.
The deposit is shown only when the booking has a date.
"""

NOTE_PAYMENTS = """---
title: Refunds
description: how refunds work
aliases: [refund, refunds]
---

# Refunds

A full refund cancels the deposit and sends a notice to the venue.
"""

NOTE_CACHE = """---
title: Cache
description: cache expiry
aliases: [cache, ttl]
---

# Cache

The cache has a five-minute ttl and is invalidated after a save.
"""

STATUS = """# Status

## 2026-12-12 - In progress

- Rewriting mee-know v1.0.

## 2026-12-11 - Done

- Green tests on the engine.

## 2026-12-10 - Section three

- OLD-SECTION-THREE must not appear in the context.
"""

# Words an honest engine uses to say "I found nothing". The check is
# deliberately loose: what matters is that the message exists, not its shape.
EMPTY_WORDS = ("empty", "no note", "no result", "nothing")


class MeeKnowTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self._tmp.name)
        self.base = base
        self.memory = base / "memory"
        self.memory.mkdir()
        self.notes = {
            "booking-empty-state.md": NOTE_BOOKING,
            "payments-refunds.md": NOTE_PAYMENTS,
            "cache-ttl.md": NOTE_CACHE,
        }
        for name, text in self.notes.items():
            (self.memory / name).write_text(text, encoding="utf-8")
        self.status = base / "STATUS.md"
        self.status.write_text(STATUS, encoding="utf-8")
        self.state = base / "state"
        self.env = dict(os.environ)
        self.env.update(
            MEE_KNOW_DIR=str(self.memory),
            MEE_KNOW_STATUS=str(self.status),
            MEE_KNOW_STATE=str(self.state),
            MEE_KNOW_BACKEND="grep",
            MEE_KNOW_ENV_FILE=str(base / "nessun-env"),
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # -- helpers -------------------------------------------------------

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        self.assertTrue(BIN.exists(), f"missing engine: {BIN}")
        return subprocess.run(
            [PY, str(BIN), *args],
            capture_output=True,
            text=True, encoding="utf-8",
            env=self.env,
            timeout=60,
            cwd=str(ROOT),
        )

    def context(self, query: str = "booking deposit", *extra: str):
        return self.run_cli("context", query, *extra)

    def state_file(self) -> pathlib.Path:
        return self.state / "last-block.json"

    def read_state(self) -> dict:
        path = self.state_file()
        self.assertTrue(path.exists(), f"missing state: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def both(self, result: subprocess.CompletedProcess[str]) -> str:
        return (result.stdout or "") + (result.stderr or "")

    # -- 1. context: door, status, results -----------------------------

    def test_01_context_has_door_status_and_results(self) -> None:
        result = self.context()
        out = result.stdout
        self.assertEqual(result.returncode, 0, self.both(result))

        # Entry door: the first line of the block introduces mee-know.
        first = next((line for line in out.splitlines() if line.strip()), "")
        self.assertIn("mee-know", first.lower(), f"first line (door): {first!r}")
        self.assertIn("entry door", first.lower(), f"first line (door): {first!r}")

        # The map comes from the frontmatter: filename · title — description.
        self.assertIn("Booking with no rows", out)

        # Status section: first 2 sections of STATUS, not the third.
        self.assertIn("STATUS", out)
        self.assertIn("In progress", out)
        self.assertIn("Green tests", out)
        self.assertNotIn("OLD-SECTION-THREE", out)

        # Results: the file about the deposit appears, with path and line.
        self.assertIn("RESULTS", out)
        self.assertIn("booking-empty-state.md", out)

    # -- 1b. the status also carries the latest section of the asked area --

    def test_01b_status_includes_asked_area_section(self) -> None:
        area_dir = self.memory / "payments"
        area_dir.mkdir()
        (area_dir / "refunds.md").write_text(NOTE_PAYMENTS, encoding="utf-8")
        self.status.write_text(
            STATUS + "\n## 2026-12-09 - payments\n\n- PAYMENTS-STATUS-LINE\n",
            encoding="utf-8",
        )
        out = self.context("payments refunds").stdout
        self.assertIn("PAYMENTS-STATUS-LINE", out)

    # -- 2. second call: same block ------------------------------------

    def test_02_second_call_reuses_the_block(self) -> None:
        first = self.context("booking deposit", "--json")
        self.assertEqual(first.returncode, 0, self.both(first))
        one = json.loads(first.stdout)
        self.assertTrue(self.state_file().exists())
        state = self.read_state()
        self.assertEqual(set(state) & {"area", "mtime", "block"}, {"area", "mtime", "block"})

        second = self.context("booking deposit", "--json")
        self.assertEqual(second.returncode, 0, self.both(second))
        two = json.loads(second.stdout)
        self.assertEqual(two["block"], one["block"], "the reused block must be identical")
        self.assertNotEqual(
            one.get("decision"),
            two.get("decision"),
            "second call: the decision must tell reuse apart from search",
        )

        # Plain text output is the same block too.
        plain1 = self.context("booking deposit")
        plain2 = self.context("booking deposit")
        self.assertEqual(plain1.returncode, 0, self.both(plain1))
        self.assertEqual(plain2.returncode, 0, self.both(plain2))
        self.assertEqual(plain2.stdout, plain1.stdout, "the reused block must be identical")

    # -- 2b. different question, same area: search again ---------------

    def test_02b_different_question_searches_again(self) -> None:
        first = self.context("booking deposit", "--json")
        self.assertEqual(first.returncode, 0, self.both(first))
        self.assertEqual(json.loads(first.stdout)["decision"], "search")
        second = self.context("panel contrast colors", "--json")
        self.assertEqual(second.returncode, 0, self.both(second))
        self.assertEqual(
            json.loads(second.stdout)["decision"], "search",
            "different question in the same area: must not reuse the block",
        )

    # -- 3. touching a note: search again ------------------------------

    def test_03_touching_a_note_triggers_search(self) -> None:
        self.assertEqual(self.context().returncode, 0)
        before = self.read_state()
        note = self.memory / "cache-ttl.md"
        later = time.time() + 30
        os.utime(note, (later, later))  # the touch, without changing the text
        result = self.context()
        self.assertEqual(result.returncode, 0, self.both(result))
        after = self.read_state()
        self.assertNotEqual(
            before.get("mtime"),
            after.get("mtime"),
            "mtime of the touched note did not trigger a new search",
        )
        self.assertIn("booking-empty-state.md", result.stdout)

    # -- 4. --json: decision, area, block ------------------------------

    def test_04_json_has_decision_area_and_block(self) -> None:
        result = self.context("booking deposit", "--json")
        self.assertEqual(result.returncode, 0, self.both(result))
        data = json.loads(result.stdout)
        for key in ("decision", "area", "block"):
            self.assertIn(key, data, f"missing key in --json: {key}")
        self.assertIsInstance(data["block"], str)
        self.assertTrue(data["block"].strip(), "empty block")
        self.assertIsInstance(data["area"], str)
        self.assertIn("In progress", data["block"])

    # -- 5. search -----------------------------------------------------

    def test_05_search_finds_the_word(self) -> None:
        result = self.run_cli("search", "deposit")
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("deposit", result.stdout.lower())

    # -- 6. gate: 2, mark, 0 -------------------------------------------

    def test_06_gate_blocks_until_mark(self) -> None:
        blocked = self.run_cli("gate", "--session", "test")
        self.assertEqual(blocked.returncode, 2, self.both(blocked))
        self.assertTrue(self.both(blocked).strip(), "the gate must say why it blocks")
        marked = self.run_cli("mark", "--session", "test")
        self.assertEqual(marked.returncode, 0, self.both(marked))
        allowed = self.run_cli("gate", "--session", "test")
        self.assertEqual(allowed.returncode, 0, self.both(allowed))

    # -- 7. empty folder: exits 0 and says so --------------------------

    def test_07_empty_folder_exits_zero_and_says_so(self) -> None:
        empty = self.base / "empty"
        empty.mkdir()
        self.env["MEE_KNOW_DIR"] = str(empty)
        result = self.context("anything at all")
        self.assertEqual(result.returncode, 0, self.both(result))
        out = self.both(result)
        # The empty folder shows in the door...
        self.assertTrue(any(word in out.lower() for word in EMPTY_WORDS), f"silent door: {out!r}")
        # ...and the RESULTS section says it too, not only the map.
        self.assertIn("--- RESULTS", out)
        results = out.split("--- RESULTS", 1)[1].lower()
        self.assertTrue(any(word in results for word in EMPTY_WORDS), f"silent results: {results!r}")

    # -- 8. no private paths in the output -----------------------------

    def test_07b_review_lists_changes_and_confirms(self) -> None:
        first = self.run_cli("review")
        self.assertEqual(first.returncode, 0)
        self.assertIn("changed since last review", first.stdout)
        ok = self.run_cli("review", "--ok")
        self.assertEqual(ok.returncode, 0)
        self.assertIn("confirmed", ok.stdout)
        again = self.run_cli("review")
        self.assertIn("nothing new", again.stdout)

    def test_07c_trigger_note_goes_whole(self) -> None:
        note = self.memory / "trigger-rule.md"
        note.write_text("---\ntitle: Model prompt rule\ntrigger: deepseek|openrouter\n---\n\nAlways read the token limit before calling an API.\n", encoding="utf-8")
        hit = self.context("fai rivedere i testi con deepseek")
        self.assertIn("Always read the token limit before calling an API.", hit.stdout)
        miss = self.context("booking deposit")
        self.assertNotIn("Always read the token limit before calling an API.", miss.stdout)


    def test_07d_superseded_note_stays_out(self) -> None:
        (self.memory / "old-rule.md").write_text(
            "---\ntitle: Old deposit rule\nstatus: superseded\ndescription: old booking deposit rule\naliases: [deposit, booking]\n---\n\nThe old deposit rule says one thing.\n",
            encoding="utf-8",
        )
        (self.memory / "new-rule.md").write_text(
            "---\ntitle: New deposit rule\ndescription: new booking deposit rule\naliases: [deposit, booking]\n---\n\nThe new deposit rule says another thing.\n",
            encoding="utf-8",
        )
        out = self.context("booking deposit")
        self.assertIn("new-rule.md", out.stdout)
        self.assertNotIn("old-rule.md", out.stdout)

    def test_07e_superseded_excluded_count_in_debug(self) -> None:
        (self.memory / "old-only.md").write_text(
            "---\ntitle: Old deposit rule\nstatus: superseded\ndescription: old booking deposit rule\naliases: [deposit, booking]\n---\n\nThe old deposit rule.\n",
            encoding="utf-8",
        )
        self.env["MEE_KNOW_DEBUG"] = "1"
        out = self.context("booking deposit")
        self.assertIn("superseded note(s) excluded", out.stderr)
        self.assertIn("1 superseded", out.stderr)
        self.assertNotIn("old-only.md", out.stdout)
    def test_08_no_private_paths_in_output(self) -> None:
        calls = [
            ("context", "booking deposit"),
            ("context", "booking deposit", "--json"),
            ("search", "deposit"),
            ("gate", "--session", "test"),
            ("mark", "--session", "test"),
            ("status",),
        ]
        for args in calls:
            result = self.run_cli(*args)
            self.assertNotIn(
                "/Users/", self.both(result), f"private path in mee-know {' '.join(args)}"
            )

    def test_09_lint_finds_broken_link_and_missing_frontmatter(self) -> None:
        (self.memory / "broken-link.md").write_text(
            "---\nname: broken-link\ndescription: a broken link\n---\n\nSee [[note-che-non-esiste]].\n",
            encoding="utf-8",
        )
        out = self.run_cli("lint")
        self.assertEqual(out.returncode, 1)
        self.assertIn("broken links: 1", out.stdout)
        self.assertIn("note-che-non-esiste", out.stdout)
        (self.memory / "no-description.md").write_text(
            "---\nname: no-description\n---\n\nSenza descrizione.\n", encoding="utf-8"
        )
        out2 = self.run_cli("lint")
        self.assertIn("missing name/title or description: 1", out2.stdout)

    def test_09b_lint_json_and_clean_notes(self) -> None:
        out = self.run_cli("lint", "--json")
        data = json.loads(out.stdout)
        self.assertEqual(data["notes"], 3)
        self.assertEqual(data["broken_links"], [])
        self.assertEqual(data["missing_frontmatter"], [])
        self.assertEqual(data["duplicate_names"], [])
        self.assertEqual(sorted(data["orphans"]), sorted(n.removesuffix(".md") for n in self.notes))
        self.assertEqual(out.returncode, 0)

    def test_10_log_appends_and_shows(self) -> None:
        out = self.run_cli("log", "ingest", "fonte", "di", "prova")
        self.assertEqual(out.returncode, 0)
        self.assertTrue((self.memory / ".mee-log" / "log.md").exists())
        shown = self.run_cli("log")
        self.assertIn("ingest fonte di prova", shown.stdout)

    def test_11_ingest_is_off_without_local_model(self) -> None:
        source = self.base / "fonte.md"
        source.write_text("una fonte", encoding="utf-8")
        self.env.pop("MEE_KNOW_CHAT_URL", None)
        self.env.pop("MEE_KNOW_CHAT_MODEL", None)
        out = self.run_cli("ingest", str(source))
        self.assertEqual(out.returncode, 1)
        self.assertIn("ingest is off", out.stdout)

    def test_12_conflicts_finds_similar_note(self) -> None:
        new = self.memory / "refunds-rule.md"
        new.write_text(
            "---\nname: refunds-rule\ndescription: how refunds work now\n---\n\n"
            "# Refunds\n\nInstead of a full refund the deposit is kept.\n",
            encoding="utf-8",
        )
        out = self.run_cli("conflicts", str(new))
        self.assertEqual(out.returncode, 0, self.both(out))
        self.assertIn("payments-refunds.md", out.stdout)
        self.assertIn("parole di cambio", out.stdout)

    def test_12b_conflicts_recent_is_silent_first_and_flags_after_change(self) -> None:
        first = self.run_cli("conflicts")
        self.assertEqual(first.returncode, 0)
        self.assertEqual(first.stdout.strip(), "")
        time.sleep(0.02)
        note = self.memory / "refunds-new.md"
        note.write_text(
            "---\nname: refunds-new\ndescription: refund rules replaced\n---\n\n"
            "# Refunds\n\nNo longer a full refund for every booking.\n",
            encoding="utf-8",
        )
        second = self.run_cli("conflicts", "--recent")
        self.assertIn("refunds-new.md", second.stdout)
        self.assertIn("payments-refunds.md", second.stdout)
        third = self.run_cli("conflicts", "--recent")
        self.assertEqual(third.stdout.strip(), "")

    # -- 13. notes that follow their source ----------------------------

    def test_13_note_goes_stale_when_source_changes(self) -> None:
        source = self.base / "slots.ts"
        source.write_text("const discount = 30;\n", encoding="utf-8")
        note = self.memory / "discount-rule.md"
        note.write_text(
            "---\ntitle: Discount rule\ndescription: how the discount is picked\n---\n\n"
            "The discount comes from the slots source file.\n",
            encoding="utf-8",
        )
        linked = self.run_cli("link", str(note), str(source))
        self.assertEqual(linked.returncode, 0, self.both(linked))
        self.assertIn("source_hash:", note.read_text(encoding="utf-8"))
        hit = self.context("discount rule")
        self.assertIn("discount-rule.md", hit.stdout)
        source.write_text("const discount = 10;\n", encoding="utf-8")
        self.env["MEE_KNOW_DEBUG"] = "1"
        gone = self.context("discount rule")
        self.assertEqual(gone.returncode, 0)
        self.assertNotIn("discount-rule.md", gone.stdout)
        self.assertIn("1 stale-source note(s) excluded", gone.stderr)
        lint = self.run_cli("lint", "--json")
        report = json.loads(lint.stdout)
        self.assertEqual(len(report["stale_sources"]), 1)
        self.assertIn("discount-rule.md", report["stale_sources"][0])
        self.assertEqual(lint.returncode, 1)
        restamped = self.run_cli("link", str(note), str(source))
        self.assertEqual(restamped.returncode, 0, self.both(restamped))
        back = self.context("discount rule")
        self.assertIn("discount-rule.md", back.stdout)

    def test_13b_relative_source_uses_source_root(self) -> None:
        src_dir = self.base / "progetto"
        src_dir.mkdir()
        (src_dir / "regola.ts").write_text("const x = 1;\n", encoding="utf-8")
        note = self.memory / "relative-rule.md"
        note.write_text(
            "---\ntitle: Relative rule\ndescription: follows a relative source\n---\n\nRule text.\n",
            encoding="utf-8",
        )
        self.env["MEE_KNOW_SOURCE_ROOT"] = str(self.base)
        linked = self.run_cli("link", str(note), "progetto/regola.ts")
        self.assertEqual(linked.returncode, 0, self.both(linked))
        self.assertIn("source: progetto/regola.ts", note.read_text(encoding="utf-8"))
        clean = self.run_cli("lint", "--json")
        self.assertEqual(json.loads(clean.stdout)["stale_sources"], [])
        (src_dir / "regola.ts").write_text("const x = 2;\n", encoding="utf-8")
        stale = self.run_cli("lint", "--json")
        self.assertEqual(len(json.loads(stale.stdout)["stale_sources"]), 1)

    # -- 14. byte cap of the injected block ----------------------------

    def test_14_block_is_cut_at_the_byte_cap(self) -> None:
        (self.memory / "big-trigger.md").write_text(
            "---\ntitle: Big rule\ntrigger: booking\ndescription: big rule\n---\n\n"
            + ("rule line\n" * 400),
            encoding="utf-8",
        )
        self.env["MEE_KNOW_MAX_BYTES"] = "1500"
        out = self.context("booking deposit", "--json")
        self.assertEqual(out.returncode, 0)
        block = json.loads(out.stdout)["block"]
        self.assertLessEqual(len(block.encode("utf-8")), 1500)
        self.assertIn("block cut at 1500 bytes", block)
        plain = self.context("booking deposit")
        self.assertLessEqual(len(plain.stdout.encode("utf-8")), 1501)

    def test_14b_no_cut_under_the_cap(self) -> None:
        out = self.context("booking deposit", "--json")
        block = json.loads(out.stdout)["block"]
        self.assertLessEqual(len(block.encode("utf-8")), 12000)
        self.assertNotIn("block cut", block)


if __name__ == "__main__":
    unittest.main(verbosity=2)
