#!/usr/bin/env python3
"""P0 regression tests: OKF v0.2, RRF, chunked embeddings, reserved names.

Every P0 behaviour has a test here, in the v1.9 "one fix, one test" style.
Standard library only; the semantic path uses a local http.server stub.
"""

from __future__ import annotations

import json
import pathlib
import sys
import threading
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

ROOT = support.ROOT
sys.path.insert(0, str(ROOT / "src"))
from mee_know import config, frontmatter  # noqa: E402
from mee_know.embed import chunk_text, query_text  # noqa: E402
from mee_know.index import rrf  # noqa: E402

OKF_NOTE = """---
type: Note
title: Widget with no availability
description: what the widget shows when there are no free rows
status: stable
tags: [booking, widget, empty-state]
stale_after: 2030-01-01T00:00:00Z
generated:
  by: human:alice
  at: 2026-12-19T09:00:00Z
verified:
  - {by: process:nightly/1, at: 2026-12-20T02:00:00Z}
  - {by: human:bob, at: 2026-12-21T10:00:00Z}
sources:
  - id: widget-spec
    resource: https://example.com/widget
    title: Widget spec
---

# Widget with no availability

OKF-PARSED-BODY with no rows and one button.
"""


class DocsDriftTest(unittest.TestCase):
    """The P0 docs fixes stay fixed (v1.9 audit item 9, repeated here)."""

    def test_no_stale_vector_file_or_v1_grep_claims(self) -> None:
        for name in ("docs/TUTORIAL.md", "CREDITS.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertNotIn("note-vectors.npz", text, name)
        tutorial = (ROOT / "docs" / "TUTORIAL.md").read_text(encoding="utf-8")
        self.assertIn("index.db", tutorial)
        self.assertNotIn("## 3. v1.0", tutorial)
        self.assertNotIn("The v1.0 in this repo", tutorial)

    def test_launch_copy_is_marked_as_archived(self) -> None:
        launch = (ROOT / "docs" / "LAUNCH.md").read_text(encoding="utf-8")
        self.assertIn("Archived copy", launch)
        self.assertIn("746 tokens", launch)

    def test_readme_documents_the_new_knobs_and_corpus(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for token in ("MEE_KNOW_EMBED_QUERY_INSTRUCTION", "Reciprocal Rank Fusion",
                      "scripts/eval.py", "mee-know okf", "OKF v0.2",
                      "Archived v1.8 measurement"):
            self.assertIn(token, readme, token)


class OkfParserTest(unittest.TestCase):
    def test_nested_okf_fields(self) -> None:
        parsed = frontmatter.parse_okf(OKF_NOTE)
        self.assertEqual(parsed["type"], "Note")
        self.assertEqual(parsed["tags"], ["booking", "widget", "empty-state"])
        self.assertEqual(parsed["status"], "stable")
        self.assertEqual(parsed["generated_by"], "human:alice")
        self.assertEqual(parsed["generated_at"], "2026-12-19T09:00:00Z")
        self.assertEqual(len(parsed["verified"]), 2)
        self.assertEqual(parsed["verified"][1]["by"], "human:bob")
        self.assertEqual(parsed["sources"][0]["id"], "widget-spec")
        self.assertEqual(parsed["sources"][0]["resource"], "https://example.com/widget")
        self.assertEqual(parsed["trust"], "human-reviewed")
        self.assertEqual(parsed["issues"], [])

    def test_block_style_sources_keep_their_first_key(self) -> None:
        raw = ("---\ntype: Note\nsources:\n  - id: ga4-schema\n"
               "    resource: https://example.com/schema\n    title: GA4 schema\n---\n\nbody\n")
        parsed = frontmatter.parse_okf(raw)
        self.assertEqual(parsed["sources"], [{
            "id": "ga4-schema", "resource": "https://example.com/schema",
            "title": "GA4 schema",
        }])

    def test_missing_type_is_a_warning_not_an_error(self) -> None:
        parsed = frontmatter.parse_okf("---\ntitle: Old note\n---\n\nbody\n")
        self.assertEqual(parsed["type"], "Note")
        self.assertEqual(parsed["status"], "stable")
        self.assertEqual(parsed["trust"], "unverified")
        self.assertTrue(any("missing type" in issue for issue in parsed["issues"]))

    def test_status_aliases_and_invalid_status(self) -> None:
        self.assertEqual(frontmatter.normalize_status("superseded"), "deprecated")
        self.assertEqual(frontmatter.normalize_status("DEPRECATED"), "deprecated")
        self.assertEqual(frontmatter.normalize_status(""), "stable")
        parsed = frontmatter.parse_okf("---\ntype: Note\nstatus: whatever\n---\n\nbody\n")
        self.assertTrue(any("invalid status" in issue for issue in parsed["issues"]))

    def test_invalid_stale_after_is_reported(self) -> None:
        parsed = frontmatter.parse_okf("---\ntype: Note\nstale_after: tomorrow\n---\n\nbody\n")
        self.assertTrue(any("invalid stale_after" in issue for issue in parsed["issues"]))
        self.assertFalse(frontmatter.is_stale_after("tomorrow"))

    def test_stale_after_deterministic_instant(self) -> None:
        now = datetime(2027, 1, 2, tzinfo=timezone.utc)
        self.assertTrue(frontmatter.is_stale_after("2020-01-01T00:00:00Z", now=now))
        self.assertFalse(frontmatter.is_stale_after("2030-01-01T00:00:00Z", now=now))
        self.assertIsNone(frontmatter.parse_instant("not a date"))

    def test_parser_never_raises(self) -> None:
        for raw in ("", "not frontmatter", "---\n[[\n\n-\n---\n", "---\n: : :\n---\n"):
            parsed = frontmatter.parse_okf(raw)
            self.assertEqual(parsed["type"], "Note")

    def test_flat_split_still_works(self) -> None:
        meta, body = frontmatter.split(OKF_NOTE)
        self.assertEqual(meta["title"], "Widget with no availability")
        self.assertIn("OKF-PARSED-BODY", body)


class FusionTest(unittest.TestCase):
    def test_rrf_uses_ranks_only(self) -> None:
        fused = rrf((["a", "b", "c"], 1.0), (["b", "c"], 1.0))
        k = config.RRF_K
        self.assertAlmostEqual(fused["a"], 1.0 / (k + 1))
        self.assertAlmostEqual(fused["b"], 1.0 / (k + 2) + 1.0 / (k + 1))
        self.assertAlmostEqual(fused["c"], 1.0 / (k + 3) + 1.0 / (k + 2))
        self.assertGreater(fused["b"], fused["c"])
        # Raw scores never enter the fusion: doubling a weight scales
        # contributions linearly, but no unbounded BM25 score can appear.
        weighted = rrf((["a", "b"], 2.0))
        self.assertAlmostEqual(weighted["a"], 2.0 / (k + 1))

    def test_rrf_pool_and_weights_are_bounded(self) -> None:
        names = ["n{}".format(i) for i in range(config.RRF_POOL + 10)]
        fused = rrf((names, 2.0), ([], 1.0))
        self.assertEqual(len(fused), config.RRF_POOL)
        self.assertAlmostEqual(fused["n0"], 2.0 / (config.RRF_K + 1))


class ChunkTest(unittest.TestCase):
    def test_long_note_is_not_truncated(self) -> None:
        body = "\n".join("LINE-{} unique sentence about the deposit rule".format(i)
                         for i in range(300))
        chunks = chunk_text(body, "Deposit rule · billing")
        self.assertGreater(len(chunks), 1)
        self.assertLessEqual(len(chunks), config.EMBED_MAX_CHUNKS)
        self.assertTrue(all(chunk.startswith("Deposit rule") for chunk in chunks))
        self.assertIn("LINE-0", chunks[0])

    def test_query_prefix_is_query_only(self) -> None:
        self.assertTrue(query_text("booking deposit").startswith("Instruct: "))
        self.assertIn("\nQuery: booking deposit", query_text("booking deposit"))
        previous = config.EMBED_QUERY_INSTRUCTION
        try:
            config.EMBED_QUERY_INSTRUCTION = ""
            self.assertEqual(query_text("booking deposit"), "booking deposit")
        finally:
            config.EMBED_QUERY_INSTRUCTION = previous


class OkfIntegrationTest(support.Case):
    def test_deprecated_note_is_excluded(self) -> None:
        self.write("booking/old.md", "---\ntype: Note\ntitle: Old deposit\n"
                   "description: old rule\nstatus: deprecated\n---\n\nOKF-DEPRECATED-SECRET\n")
        result = self.context("OKF-DEPRECATED-SECRET", "--json", "--explain")
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertEqual(json.loads(result.stdout)["results"], [])
        self.assertIn("booking/old.md", self.explain(result)["superseded"])

    def test_expired_stale_after_is_excluded_and_explained(self) -> None:
        self.write("booking/expired.md", "---\ntype: Note\ntitle: Expired note\n"
                   "description: expired\nstale_after: 2020-01-01T00:00:00Z\n"
                   "---\n\nOKF-EXPIRED-SECRET\n")
        result = self.context("OKF-EXPIRED-SECRET", "--json", "--explain")
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertEqual(json.loads(result.stdout)["results"], [])
        data = self.explain(result)
        self.assertIn(["booking/expired.md", "stale_after"], data["unverifiable"])

    def test_lint_reports_okf_warnings_without_failing(self) -> None:
        self.write("booking/bad-okf.md", "---\ntype: Note\ntitle: Bad OKF\n"
                   "description: bad instant\nstale_after: tomorrow\n---\n\nOKF-BAD-INSTANT\n")
        result = self.run_cli("lint", "--json")
        data = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertTrue(any("invalid stale_after" in issue for issue in data["okf_issues"]))
        self.assertTrue(any("missing type" in issue for issue in data["okf_issues"]))

    def test_okf_catalog_and_log_are_reserved(self) -> None:
        first = self.run_cli("okf", "--write", "--json")
        self.assertEqual(first.returncode, 0, self.both(first))
        payload = json.loads(first.stdout)
        self.assertIn("index.md", payload["index"])
        catalog = (self.memory / "index.md").read_text(encoding="utf-8")
        self.assertIn("type: Index", catalog)
        self.assertIn("booking/no-availability", catalog)
        log = (self.memory / "log.md").read_text(encoding="utf-8")
        self.assertEqual(log.count(payload["entry"]), 1)
        second = self.run_cli("okf", "--write", "--json")
        self.assertEqual(second.returncode, 0, self.both(second))
        self.assertEqual(log, (self.memory / "log.md").read_text(encoding="utf-8"))
        lint = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(lint["notes"], len(self.notes))
        self.assertNotIn("index.md", self.run_cli("search", "Index").stdout)


class ConstantHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    inputs: list[str] = []

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        ConstantHandler.inputs.extend(payload.get("input") or [])
        body = json.dumps(
            {"data": [{"embedding": [1.0, 0.5], "index": number}
                      for number, _ in enumerate(payload.get("input") or [])]}
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


class SemanticP0Test(support.Case):
    """Constant vectors: the only thing that can break a tie is OKF trust."""

    def setUp(self) -> None:
        super().setUp()
        self.write("booking/verified.md", OKF_NOTE)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), ConstantHandler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:{}/v1/embeddings".format(self.server.server_address[1])

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def test_rrf_fusion_still_ranks_and_human_review_wins_the_tie(self) -> None:
        env = {"MEE_KNOW_BACKEND": "semantic", "MEE_KNOW_EMBED_URL": self.url,
               "MEE_KNOW_SESSION": "p0-semantic"}
        result = self.run_cli("context", "OKF-PARSED-BODY", "--json", "--explain",
                              env_extra=env)
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertTrue(self.explain(result)["semantic"],
                        "the stub answered but RRF fusion was not used")
        results = json.loads(result.stdout)["results"]
        self.assertTrue(results)
        self.assertEqual(results[0]["path"], "booking/verified.md", results)

    def test_a_long_note_reaches_the_endpoint_as_several_chunks(self) -> None:
        body = "\n".join("filler line {}".format(i) for i in range(300))
        self.write("booking/long.md", "---\ntype: Note\ntitle: Long note\n"
                   "description: long note\n---\n\n" + body + "\nCHUNK-TAIL-MARKER\n")
        ConstantHandler.inputs = []
        result = self.run_cli(
            "context", "CHUNK-TAIL-MARKER", "--json", "--explain",
            env_extra={"MEE_KNOW_BACKEND": "semantic", "MEE_KNOW_EMBED_URL": self.url,
                       "MEE_KNOW_SESSION": "p0-long"},
        )
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertTrue(self.explain(result)["semantic"])
        documents = [text for text in ConstantHandler.inputs
                     if not text.startswith("Instruct: ")]
        self.assertGreater(len(documents), 1, "the note was embedded as one truncated text")
        self.assertTrue(any("CHUNK-TAIL-MARKER" in text for text in documents),
                        "the tail of the long note was truncated away")

    def test_second_call_reuses_cached_chunk_vectors_and_prefixes_only_the_query(self) -> None:
        env = {"MEE_KNOW_BACKEND": "semantic", "MEE_KNOW_EMBED_URL": self.url,
               "MEE_KNOW_SESSION": "p0-cache"}
        ConstantHandler.inputs = []
        first = self.run_cli("context", "OKF-PARSED-BODY", "--explain", env_extra=env)
        self.assertTrue(self.explain(first)["semantic"])
        self.assertTrue(any("OKF-PARSED-BODY" in text for text in ConstantHandler.inputs),
                        "no document chunk was embedded")
        self.assertTrue(any(text.startswith("Instruct: ") for text in ConstantHandler.inputs))
        self.assertTrue(all(not text.startswith("Instruct: ") or "Query:" in text
                            for text in ConstantHandler.inputs))
        # A fresh session must search again, but document chunks are cached in
        # SQLite: the endpoint sees the prefixed query and nothing else.
        ConstantHandler.inputs = []
        second = self.run_cli("context", "widget button", "--json", "--explain",
                              env_extra=dict(env, MEE_KNOW_SESSION="p0-cache-2"))
        self.assertEqual(second.returncode, 0, self.both(second))
        self.assertTrue(self.explain(second)["semantic"])
        self.assertEqual(len(ConstantHandler.inputs), 1, ConstantHandler.inputs)
        self.assertTrue(ConstantHandler.inputs[0].startswith("Instruct: "))


if __name__ == "__main__":
    unittest.main()
