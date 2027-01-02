#!/usr/bin/env python3
"""P1 regression tests: VS Code CLI extension, briefing, skill, Obsidian.

Standard library only. The VS Code extension is checked as an asset (JSON
shape, CommonJS syntax with `node --check` when available, CLI-only API use),
the briefing/related/backlinks behaviour through the real CLI, and the
semantic "related" path with the same local stub used in tests/test_p0.py.
"""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

ROOT = support.ROOT
EXT = ROOT / "extensions" / "vscode"
SKILL = ROOT / "skills" / "mee-know" / "SKILL.md"


class ExtensionAssetTest(unittest.TestCase):
    def test_manifest_is_cli_only(self) -> None:
        manifest = json.loads((EXT / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["main"], "./extension.js")
        self.assertEqual(manifest["engines"]["vscode"], "^1.109.0")
        commands = {item["command"] for item in manifest["contributes"]["commands"]}
        self.assertEqual(commands, {
            "mee-know.context", "mee-know.showContext",
            "mee-know.briefing", "mee-know.status",
        })
        self.assertEqual(manifest["contributes"]["chatSkills"],
                         [{"path": "./skills/mee-know/SKILL.md"}])
        contributes = json.dumps(manifest["contributes"]).lower()
        for forbidden in ("mcp", "languagemodeltools", "chatparticipants"):
            self.assertNotIn(forbidden, contributes, forbidden)
        self.assertNotIn("dependencies", manifest, "the extension must have no npm dependencies")

    def test_extension_js_is_valid_and_uses_only_the_cli(self) -> None:
        source = (EXT / "extension.js").read_text(encoding="utf-8")
        for token in ("node:child_process", "context", "--", "workbench.action.chat.open",
                      "isPartialQuery", "shell: false", "MEE_KNOW_MAX_BYTES"):
            self.assertIn(token, source, token)
        for forbidden in ("createChatParticipant", "registerTool", "vscode.lm", "mcp"):
            self.assertNotIn(forbidden, source, forbidden)
        if shutil.which("node"):
            result = subprocess.run(["node", "--check", str(EXT / "extension.js")],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_skill_is_valid_and_in_sync_with_the_extension_copy(self) -> None:
        text = SKILL.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        frontmatter = text.split("---", 2)[1]
        self.assertIn("name: mee-know", frontmatter)
        self.assertIn("description:", frontmatter)
        self.assertEqual(SKILL.parent.name, "mee-know")
        self.assertLessEqual(len(re.search(r"^description: (.+)$", frontmatter, re.M).group(1)), 1024)
        self.assertIn("mee-know context --", text)
        self.assertNotIn("MCP", text.replace("no MCP", "").replace("an MCP", ""))
        self.assertEqual(text, (EXT / "skills" / "mee-know" / "SKILL.md").read_text(encoding="utf-8"))

    def test_zero_code_fallback_examples_are_usable(self) -> None:
        tasks = json.loads((EXT / "examples" / "tasks.json").read_text(encoding="utf-8"))
        self.assertIn("mee-know context --", tasks["tasks"][0]["command"])
        instructions = (EXT / "examples" / "copilot-instructions.md").read_text(encoding="utf-8")
        self.assertIn("mee-know context --", instructions)
        readme = (EXT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Chat Participant API is deprecated", readme)
        self.assertIn("no pre-answer hook API", readme)
        self.assertIn("workbench.action.chat.open", readme)


class InstallerExtrasTest(unittest.TestCase):
    """The opt-in installer flags copy CLI-first assets, nothing else."""

    def test_skill_and_vscode_install_are_opt_in_and_idempotent(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            dry = subprocess.run(
                [support.PY, str(ROOT / "scripts" / "install.py"), "--root", tmp,
                 "--no-cli", "--skill", "--vscode", "--dry-run"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=60,
            )
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertEqual(list(root.rglob("*")), [], "dry-run wrote files")
            args = [support.PY, str(ROOT / "scripts" / "install.py"), "--root", tmp,
                    "--no-cli", "--skill", "--vscode"]
            first = subprocess.run(args, capture_output=True, text=True, cwd=str(ROOT), timeout=60)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            skill = root / ".copilot" / "skills" / "mee-know" / "SKILL.md"
            manifest = root / ".vscode" / "extensions" / "mee-ware.mee-know-0.1.0" / "package.json"
            self.assertEqual(skill.read_text(encoding="utf-8"), SKILL.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["name"], "mee-know")
            check = subprocess.run(
                [support.PY, str(ROOT / "scripts" / "install.py"), "--root", tmp, "--check"],
                capture_output=True, text=True, cwd=str(ROOT), timeout=60,
            )
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            second = subprocess.run(args, capture_output=True, text=True, cwd=str(ROOT), timeout=60)
            self.assertIn("identical:", second.stdout)


class ConstantHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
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


class BriefingTest(support.Case):
    def test_briefing_print_is_marked_and_bounded(self) -> None:
        result = self.run_cli("briefing")
        self.assertEqual(result.returncode, 0, self.both(result))
        text = result.stdout
        self.assertIn("<!-- MEE-KNOW:START -->", text)
        self.assertIn("<!-- MEE-KNOW:END -->", text)
        self.assertIn("Rules: don't invent", text)
        self.assertIn("booking, general", text)
        self.assertIn("no-availability.md", text)
        self.assertLessEqual(len(text.encode("utf-8")), 3000 + 200)
        small = self.run_cli("briefing", env_extra={"MEE_KNOW_BRIEFING_BYTES": "400"})
        self.assertIn("briefing cut at 400 bytes", small.stdout)
        self.assertIn("<!-- MEE-KNOW:END -->", small.stdout)
        self.assertLessEqual(len(small.stdout.encode("utf-8")), 400 + 2)

    def test_write_is_idempotent_and_preserves_the_rest_of_the_file(self) -> None:
        path = self.base / "AGENTS.md"
        path.write_text("# My instructions\n\nDo not delete this line.\n", encoding="utf-8")
        env = {"MEE_KNOW_AGENTS": str(path)}
        first = self.run_cli("briefing", "--write", "--file", str(path), "--json", env_extra=env)
        self.assertEqual(first.returncode, 0, self.both(first))
        self.assertTrue(json.loads(first.stdout)["changed"])
        written = path.read_text(encoding="utf-8")
        self.assertIn("Do not delete this line.", written)
        self.assertEqual(written.count("<!-- MEE-KNOW:START -->"), 1)
        second = self.run_cli("briefing", "--write", "--file", str(path), "--json", env_extra=env)
        self.assertFalse(json.loads(second.stdout)["changed"])
        self.assertEqual(written, path.read_text(encoding="utf-8"))
        # Re-running after a note change still replaces only the marked section.
        self.write("booking/new.md", "---\ntitle: New note\ndescription: new\n---\n\nnew body\n")
        third = self.run_cli("briefing", "--write", "--file", str(path), "--json", env_extra=env)
        self.assertTrue(json.loads(third.stdout)["changed"])
        final = path.read_text(encoding="utf-8")
        self.assertIn("Do not delete this line.", final)
        self.assertIn("new.md", final)
        self.assertEqual(final.count("<!-- MEE-KNOW:END -->"), 1)


class ObsidianTest(support.Case):
    def test_backlinks_are_exact_and_wikilinks_use_aliases(self) -> None:
        self.write("booking/links.md", "---\ntitle: Link hub\ndescription: links\n---\n\n"
                   "See [[no-availability|the widget]] and [[empty state]] and [[refunds#notice]].\n")
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(data["broken_links"], [])
        self.assertEqual(data["ambiguous_links"], [])
        self.assertEqual(data["backlinks"]["no-availability"], ["booking/links.md"])
        self.assertEqual(data["backlinks"]["refunds"], ["booking/links.md"])
        self.assertEqual(data["backlinks"]["cache-ttl"], [])
        printed = self.run_cli("lint").stdout
        self.assertIn("backlinks (notes linking to a note)", printed)
        self.assertIn("no-availability <- booking/links.md", printed)

    def test_dot_obsidian_and_reserved_files_are_not_notes(self) -> None:
        self.write(".obsidian/some-note.md", "---\ntitle: Config note\ndescription: config\n---\n\nOBSIDIAN-SECRET\n")
        (self.memory / ".obsidian" / "workspace.json").write_text("{}", encoding="utf-8")
        (self.memory / "index.md").write_text("# Catalog\n\nRESERVED-SECRET\n", encoding="utf-8")
        (self.memory / "log.md").write_text("# Log\n\nRESERVED-LOG\n", encoding="utf-8")
        data = json.loads(self.run_cli("lint", "--json").stdout)
        self.assertEqual(data["notes"], len(self.notes))
        result = self.run_cli("context", "OBSIDIAN-SECRET RESERVED-SECRET", "--json")
        block = json.loads(result.stdout)["block"]
        self.assertNotIn("OBSIDIAN-SECRET", block.replace("OBSIDIAN-SECRET RESERVED-SECRET", ""))
        self.assertNotIn("RESERVED-SECRET", block.replace("OBSIDIAN-SECRET RESERVED-SECRET", ""))

    def test_related_uses_word_overlap_without_an_endpoint(self) -> None:
        result = self.run_cli("related", "no-availability", "--json",
                              env_extra={"MEE_KNOW_EMBED_URL": "http://127.0.0.1:1/v1/embeddings"})
        self.assertEqual(result.returncode, 0, self.both(result))
        rows = json.loads(result.stdout)
        self.assertTrue(rows)
        self.assertLessEqual(len(rows), 5)
        self.assertTrue(all(row["mode"] == "terms" for row in rows))
        self.assertTrue(all(row["score"] > 0 for row in rows))
        self.assertNotIn("booking/no-availability.md", [row["path"] for row in rows])
        self.assertEqual(json.loads(self.run_cli("related", "does-not-exist", "--json").stdout), [])

    def test_related_uses_cached_vectors_after_a_semantic_search(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), ConstantHandler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = "http://127.0.0.1:{}/v1/embeddings".format(server.server_address[1])
            warm = self.run_cli("context", "booking deposit", "--json",
                                env_extra={"MEE_KNOW_BACKEND": "semantic",
                                           "MEE_KNOW_EMBED_URL": url,
                                           "MEE_KNOW_SESSION": "p1-warm"})
            self.assertEqual(warm.returncode, 0, self.both(warm))
            # The endpoint is gone: related must read the vectors from SQLite.
            rows = json.loads(self.run_cli(
                "related", "booking/no-availability.md", "--json",
                env_extra={"MEE_KNOW_EMBED_URL": "http://127.0.0.1:1/v1/embeddings"}).stdout)
            self.assertTrue(rows)
            self.assertTrue(all(row["mode"] == "vectors" for row in rows), rows)
        finally:
            server.shutdown()
            server.server_close()

    def test_obsidian_documents_the_compatibility(self) -> None:
        doc = (ROOT / "docs" / "OBSIDIAN.md").read_text(encoding="utf-8")
        for token in (".obsidian/", "[[note", "aliases", "backlinks", "mee-know related",
                      "MEE_KNOW_MAX_BYTES"):
            self.assertIn(token, doc, token)


class DocsP1Test(unittest.TestCase):
    def test_readme_documents_the_p1_commands_and_the_cli_only_choice(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for token in ("mee-know briefing", "mee-know related", "mee-know okf",
                      "extensions/vscode", "skills/mee-know/SKILL.md", "docs/OBSIDIAN.md",
                      "chat.useAgentsMdFile", "MEE_KNOW_BRIEFING_BYTES"):
            self.assertIn(token, readme, token)
        self.assertIn("no mcp", readme.lower())


if __name__ == "__main__":
    unittest.main()
