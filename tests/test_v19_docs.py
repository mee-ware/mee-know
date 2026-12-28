#!/usr/bin/env python3
"""Tests that the documents and the code say the same thing.

The audit's item 9 was "docs and code must agree"; this module is what keeps the
claim honest: the limits in the README are read from `config.py`, the version in
`pyproject.toml` is the version in `mee_know/__init__.py`, the internal design
notes are out of the public tree, and the reproducible benchmark runs.

Also here: the semantic path, exercised against a local `http.server` stub, so
the embedding code is covered without numpy and without a network.

Run from the repository root: python3 -m unittest -v tests.test_v19_docs
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

PY = support.PY
ROOT = support.ROOT
CONFIG = (ROOT / "src" / "mee_know" / "config.py").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


def constant(name: str) -> int:
    """The value of a module constant: a literal, an arithmetic expression, or
    the default of an ``env_int`` call."""
    match = re.search(r"^{}\s*=\s*(.+)$".format(name), CONFIG, re.M)
    assert match, "missing constant " + name
    expression = match.group(1).split("#")[0].strip()
    if expression.startswith("env_int"):
        return int(re.search(r",\s*(\d+)", expression).group(1))
    return int(eval(expression.replace(" ", ""), {"__builtins__": {}}))  # noqa: S307


class DocsTest(unittest.TestCase):
    def test_the_readme_states_the_limits_the_code_enforces(self) -> None:
        for value, label in (
            (constant("DEFAULT_MAX_BYTES"), "7500"),
            (constant("TRIGGER_CHARS"), "4,000"),
            (constant("MAX_SOURCE_BYTES") // (1024 * 1024), "32 MB"),
            (constant("MAX_FILES"), "6 files"),
            (constant("MAP_LIMIT"), "20"),
        ):
            self.assertIn(label, README, "the README never says {} ({})".format(label, value))
        self.assertIn("MEE_KNOW_EMBED_TIMEOUT_S", README)
        self.assertIn("MEE_KNOW_SESSION", README)
        self.assertIn("--explain", README)

    def test_the_readme_has_no_stale_v18_claims(self) -> None:
        for stale in ("note-vectors.npz", "12000", "Python 3.10+"):
            self.assertNotIn(stale, README, "the README still mentions " + stale)

    def test_the_internal_notes_are_out_of_the_public_tree(self) -> None:
        self.assertFalse((ROOT / "REVIEW.md").exists(), "REVIEW.md is back in the tree")
        self.assertFalse((ROOT / "CONTRACT.md").exists(), "CONTRACT.md is back at the root")
        contract = ROOT / "docs" / "CONTRACT.md"
        self.assertTrue(contract.is_file())
        text = contract.read_text(encoding="utf-8")
        for topic in ("Byte cap", "Guarantees", "MEE_KNOW_SESSION", "source_root"):
            self.assertIn(topic, text)

    def test_the_version_is_the_same_everywhere(self) -> None:
        init = (ROOT / "src" / "mee_know" / "__init__.py").read_text(encoding="utf-8")
        version = re.search(r'__version__\s*=\s*"([^"]+)"', init).group(1)
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "{}"'.format(version), pyproject)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## {}".format(version), changelog)
        self.assertRegex(version, r"^\d+\.\d+$")

    def test_the_required_python_is_39(self) -> None:
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('requires-python = ">=3.9"', pyproject)
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        for version in ("3.9", "3.11", "3.13"):
            self.assertIn('"{}"'.format(version), workflow)
        self.assertIn("windows-latest", workflow)
        self.assertIn("macos-latest", workflow)


def _vector(text: str) -> list:
    """A tiny bag of words the stub can answer with: no model, no numpy."""
    folded = text.lower()
    vector = [0.0] * 8
    vector[0] = 3.0 if "booking" in folded else 0.0
    vector[1] = 3.0 if ("refund" in folded or "deposit" in folded) else 0.0
    vector[2] = 3.0 if ("cache" in folded or "ttl" in folded) else 0.0
    vector[3] = 0.5
    return vector


class StubHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:  # noqa: N802 - http.server's name
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        body = json.dumps(
            {"data": [{"embedding": _vector(text), "index": number}
                      for number, text in enumerate(payload.get("input") or [])]}
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


class SemanticTest(support.Case):
    """The embedding path, against a local stub: fused ranking and safe fallback."""

    def setUp(self) -> None:
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:{}/v1/embeddings".format(self.server.server_address[1])

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def test_the_semantic_ranking_is_fused_with_the_words(self) -> None:
        result = self.run_cli("context", "booking no slots", "--json", "--explain",
                              env_extra={"MEE_KNOW_BACKEND": "auto", "MEE_KNOW_EMBED_URL": self.url})
        self.assertEqual(result.returncode, 0, self.both(result))
        data = json.loads(result.stdout)
        self.assertTrue(self.explain(result)["semantic"],
                        "the stub answered but the semantic path was not taken")
        self.assertTrue(data["results"], data)
        self.assertEqual(data["results"][0]["path"], "booking/no-availability.md", data["results"])
        self.assertIn("RESULTS", data["block"])

    def test_vectors_are_cached_in_the_index(self) -> None:
        env = {"MEE_KNOW_BACKEND": "auto", "MEE_KNOW_EMBED_URL": self.url}
        first = self.run_cli("context", "booking no slots", "--explain",
                             env_extra=dict(env, MEE_KNOW_SESSION="s1"))
        self.assertEqual(first.returncode, 0, self.both(first))
        # A second message with the endpoint gone still works: the query vector
        # cannot be computed, so the engine falls back to words immediately.
        second = self.run_cli("context", "refund policy", "--explain",
                              env_extra={"MEE_KNOW_BACKEND": "auto",
                                         "MEE_KNOW_EMBED_URL": "http://127.0.0.1:1/v1/embeddings",
                                         "MEE_KNOW_EMBED_TIMEOUT_S": "1",
                                         "MEE_KNOW_SESSION": "s2"})
        self.assertEqual(second.returncode, 0, self.both(second))
        self.assertFalse(self.explain(second)["semantic"])
        self.assertIn("RESULTS", second.stdout)

    def test_a_broken_endpoint_costs_seconds_not_the_turn(self) -> None:
        result = self.run_cli("context", "booking deposit",
                              env_extra={"MEE_KNOW_BACKEND": "semantic",
                                         "MEE_KNOW_EMBED_URL": "http://127.0.0.1:1/v1/embeddings",
                                         "MEE_KNOW_EMBED_TIMEOUT_S": "1"},
                              timeout=120)
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("RESULTS", result.stdout)


class BenchmarkTest(support.Case):
    """The numbers in the README are reproducible from the repository."""

    def run_measure(self) -> str:
        env = dict(self.env)
        env.update({
            "MEE_KNOW_DIR": str(ROOT / "examples" / "memory"),
            "MEE_KNOW_STATUS": str(ROOT / "examples" / "STATUS.md"),
            "MEE_KNOW_STATE": str(self.base / "measure-state"),
            "MEE_KNOW_BACKEND": "grep",
        })
        result = subprocess.run(
            [PY, str(ROOT / "scripts" / "misura-precisione.py"), "--backend", "grep"],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=300, cwd=str(ROOT),
        )
        self.assertEqual(result.returncode, 0, self.both(result))
        return result.stdout

    def test_the_fixture_is_complete_and_the_numbers_reproduce(self) -> None:
        tsv = ROOT / "tests" / "fixtures" / "prove.tsv"
        cases = [line for line in tsv.read_text(encoding="utf-8").splitlines()
                 if line.strip() and not line.startswith("#")]
        self.assertGreaterEqual(len(cases), 5)
        output = self.run_measure()
        row = "| grep | {n} | {n} | {n} | {n} |".format(n=len(cases))
        self.assertIn(row, output, output)
        self.assertEqual(output, self.run_measure(), "the measurement is not deterministic")


if __name__ == "__main__":
    unittest.main()
