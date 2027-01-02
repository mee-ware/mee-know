#!/usr/bin/env python3
"""The 2027-01 benchmark numbers in the docs must agree with the record.

The corpus lives on another branch, so CI cannot re-run the measurement. This
module locks the *published* numbers to `benchmarks/RESULTS-2027-01-02.md`
instead: if someone edits a number in one place, a red test says where.
"""

from __future__ import annotations

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

ROOT = support.ROOT
RECORD = (ROOT / "benchmarks" / "RESULTS-2027-01-02.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
CHANGELOG = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
TUTORIAL = (ROOT / "docs" / "TUTORIAL.md").read_text(encoding="utf-8")

ROWS = {"grep": (85, 114, 119), "auto": (85, 111, 120), "semantic": (85, 111, 120)}


class BenchmarkRecordTest(unittest.TestCase):
    def test_record_describes_the_corpus_and_the_endpoint(self) -> None:
        for token in ("benchmark-corpus-2027-01", "1ff7a95", "42 English notes",
                      "122 paraphrased", "20 don't-know traps", "not Qwen3",
                      "scripts/embedding-lsa.py", "0/20", "3631 bytes"):
            self.assertIn(token, RECORD, token)

    def test_every_backend_row_is_in_the_record(self) -> None:
        for backend, (top1, top6, top40) in ROWS.items():
            row = "| `{}` (".format(backend)
            self.assertIn(row, RECORD, backend)
            self.assertIn("| {} | {} | {} | 0 | 122 |".format(top1, top6, top40), RECORD)

    def test_readme_matches_the_record(self) -> None:
        for backend, (top1, top6, top40) in ROWS.items():
            self.assertIn("| `{}` (".format(backend), README)
            self.assertIn("| {} | {} | {} | 0 | 122 answers |".format(top1, top6, top40),
                          README)
        for token in ("RESULTS-2027-01-02.md", "0/20", "not Qwen3", "3631 bytes",
                      "Archived v1.8 measurement"):
            self.assertIn(token, README, token)

    def test_changelog_and_tutorial_match_the_record(self) -> None:
        self.assertIn("| `grep` | 85 | 114 | 119 | 0/20 |", CHANGELOG)
        self.assertIn("| `auto` | 85 | 111 | 120 | 0/20 |", CHANGELOG)
        self.assertIn("| `semantic` | 85 | 111 | 120 | 0/20 |", CHANGELOG)
        for token in ("85 / 114 / 119", "85 / 111 / 120", "not Qwen3",
                      "Archived historical run"):
            self.assertIn(token, TUTORIAL, token)

    def test_lsa_endpoint_is_a_dev_tool_not_a_runtime_dependency(self) -> None:
        script = (ROOT / "scripts" / "embedding-lsa.py").read_text(encoding="utf-8")
        self.assertIn("NOT Qwen3", script)
        self.assertIn("pip install scikit-learn", script)
        self.assertNotIn("mee_know", script.replace("mee-know", ""))
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("dependencies = []", pyproject)
        self.assertNotIn("scikit-learn", pyproject)


if __name__ == "__main__":
    unittest.main()
