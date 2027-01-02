#!/usr/bin/env python3
"""The shipped P0 eval corpus is a CI regression, not just a script.

24 synthetic notes, 24 paraphrased questions and 24 don't-know traps; both the
retrieval gate and the "don't invent" gate must stay green, and the measurement
must be deterministic. No network, numpy or embedding endpoint is needed.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

ROOT = support.ROOT
FIXTURES = ROOT / "tests" / "fixtures" / "eval"
SCRIPT = ROOT / "scripts" / "eval.py"


class EvalCorpusTest(unittest.TestCase):
    def run_eval(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env.update({
            "MEE_KNOW_DIR": str(FIXTURES / "notes"),
            "MEE_KNOW_STATUS": str(FIXTURES / "STATUS.md"),
        })
        env.pop("MEE_KNOW_STATE", None)
        env.pop("MEE_KNOW_EMBED_URL", None)
        for key in ("MEE_KNOW_MAX_BYTES", "MEE_KNOW_SESSION", "MEE_KNOW_SOURCE_ROOT",
                    "MEE_KNOW_DEBUG", "MEE_KNOW_RESULT_FILES"):
            env.pop(key, None)
        return subprocess.run(
            [support.PY, str(SCRIPT), "--backend", "grep", *args],
            capture_output=True, text=True, encoding="utf-8", env=env,
            cwd=str(ROOT), timeout=300,
        )

    def test_the_corpus_is_complete(self) -> None:
        rows = [line for line in (FIXTURES / "questions.tsv").read_text(
            encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
        answers = [row for row in rows if "\t-" not in row]
        traps = [row for row in rows if "\t-" in row]
        self.assertEqual(len(answers), 24)
        self.assertEqual(len(traps), 24)
        self.assertEqual(len(list((FIXTURES / "notes").rglob("*.md"))), 24)

    def test_the_retrieval_and_dont_know_gates_are_green(self) -> None:
        result = self.run_eval("--gate")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("| grep | 24 | 24 | 24 | 24 | 24 |", result.stdout)

    def test_the_measurement_is_deterministic(self) -> None:
        self.assertEqual(self.run_eval().stdout, self.run_eval().stdout)


if __name__ == "__main__":
    unittest.main()
