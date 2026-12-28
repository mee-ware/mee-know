#!/usr/bin/env python3
"""Tests for the hooks and the installer.

Covered here: the installer copies an explicit manifest and nothing else, the
Stop hook that talks to Groq is *not* in it, every adapter passes ``--`` so a
question starting with a dash stays a question, and a failing CLI never takes
the turn down with it.

Run from the repository root: python3 -m unittest -v tests.test_v19_hooks
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import support  # noqa: E402

PY = support.PY
ROOT = support.ROOT
INSTALLER = ROOT / "scripts" / "install.py"
HOOKS = ROOT / "hooks"


def load_hook(path: pathlib.Path, name: str):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class InstallerTest(support.Case):
    """One manifest, one installer, no surprises."""

    def setUp(self) -> None:
        super().setUp()
        self.home = self.base / "home"
        for marker in (".claude", ".codex", ".config/opencode", ".dsh"):
            (self.home / marker).mkdir(parents=True)

    def install(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([PY, str(INSTALLER), "--root", str(self.home), *args],
                              capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=str(ROOT))

    def test_install_copies_the_manifest(self) -> None:
        result = self.install()
        self.assertEqual(result.returncode, 0, self.both(result))
        expected = [
            ".claude/hooks/kb-context.py",
            ".claude/hooks/controlla-simili.py",
            ".codex/hooks/kb-context.py",
            ".config/opencode/plugin/mee-know-context.js",
            ".config/opencode/plugins/mee-know/index.js",
            ".dsh/plugins/mee-know/index.js",
        ]
        for name in expected:
            self.assertTrue((self.home / name).is_file(), "not installed: " + name)
        # And nothing else: no state, no notes, no optional hook.
        installed = sorted(
            str(path.relative_to(self.home)) for path in self.home.rglob("*") if path.is_file()
        )
        self.assertFalse([name for name in installed if name.endswith(".bak")], installed)
        self.assertFalse([name for name in installed if "cattura" in name],
                         "the Groq Stop hook was installed by default: {}".format(installed))

    def test_check_detects_drift_and_clean_install_passes(self) -> None:
        self.install()
        self.assertEqual(self.install("--check").returncode, 0)
        hook = self.home / ".claude" / "hooks" / "kb-context.py"
        hook.write_text("# local edit\n", encoding="utf-8")
        check = self.install("--check")
        self.assertEqual(check.returncode, 1)
        self.assertIn("different:", check.stdout)

    def test_dry_run_writes_nothing(self) -> None:
        result = self.install("--dry-run", "--no-cli")
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("[dry-run]", result.stdout)
        self.assertEqual([path for path in self.home.rglob("*") if path.is_file()], [])

    def test_only_installs_the_host_that_exists(self) -> None:
        home = self.base / "home2"
        (home / ".claude").mkdir(parents=True)
        result = subprocess.run([PY, str(INSTALLER), "--root", str(home), "--no-cli"],
                                capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=str(ROOT))
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertTrue((home / ".claude/hooks/kb-context.py").is_file())
        self.assertFalse((home / ".codex").exists())
        self.assertIn("skip codex", result.stdout)

    def test_existing_files_are_backed_up(self) -> None:
        hook = self.home / ".codex" / "hooks" / "kb-context.py"
        hook.parent.mkdir(parents=True)
        hook.write_text("# the old version\n", encoding="utf-8")
        result = self.install("--no-cli")
        self.assertEqual(result.returncode, 0, self.both(result))
        backups = list(hook.parent.glob("kb-context.py.bak-*"))
        self.assertEqual(len(backups), 1, result.stdout)
        self.assertIn("the old version", backups[0].read_text(encoding="utf-8"))

    def test_shell_wrappers_have_no_crlf(self) -> None:
        # A CRLF shell script is a syntax error, and a Windows checkout with
        # core.autocrlf=true produces exactly that. Checked without bash, so the
        # failure reads the same on every platform (.gitattributes pins LF).
        for name in ("scripts/install.sh", "installa.sh", "scripts/check.sh", "bin/mee-know"):
            path = ROOT / name
            self.assertTrue(path.is_file(), "missing " + name)
            self.assertNotIn(b"\r\n", path.read_bytes(), "CRLF line endings in " + name)

    def test_shell_wrappers_are_syntax_clean(self) -> None:
        self.assertTrue(os.access(str(ROOT / "scripts" / "install.sh"), os.R_OK))
        if os.name == "nt":
            # `bash -n` in a child process on the Windows runners exits 1 with an
            # empty stderr, whatever the script; the audit step still executes
            # scripts/check.sh through bash on every leg, which parses it.
            probe = subprocess.run(["bash", "-c", "exit 0"], capture_output=True)
            self.assertEqual(probe.returncode, 0, "bash is not usable here")
            return
        for name in ("scripts/install.sh", "installa.sh", "scripts/check.sh"):
            check = subprocess.run(["bash", "-n", name], capture_output=True,
                                   text=True, encoding="utf-8", cwd=str(ROOT))
            self.assertEqual(check.returncode, 0,
                             "{}: {}".format(name, (check.stderr or "").strip()))


class HookContractTest(support.Case):
    """Never block, always exit 0, silent on failure."""

    def setUp(self) -> None:
        super().setUp()
        self.module = load_hook(HOOKS / "claude-code" / "kb-context.py", "kb_context_hook")

    def run_hook(self, event: dict | str, env_extra: dict | None = None):
        env = dict(self.env)
        if env_extra:
            env.update(env_extra)
        payload = event if isinstance(event, str) else json.dumps(event)
        return subprocess.run([PY, str(HOOKS / "claude-code" / "kb-context.py")],
                              input=payload, capture_output=True, text=True, encoding="utf-8",
                              env=env, timeout=120, cwd=str(ROOT))

    def test_hook_returns_the_block(self) -> None:
        result = self.run_hook({"prompt": "booking deposit"})
        self.assertEqual(result.returncode, 0, self.both(result))
        payload = json.loads(result.stdout)
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("entry door", context.lower())
        self.assertIn("RESULTS", context)
        self.assertEqual(payload["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_hook_survives_a_dash_prompt(self) -> None:
        for prompt in ("--help", "-h", "--version"):
            result = self.run_hook({"prompt": prompt})
            self.assertEqual(result.returncode, 0, self.both(result))
            payload = json.loads(result.stdout)
            context = payload["hookSpecificOutput"]["additionalContext"]
            self.assertIn("entry door", context.lower(),
                          "a dash prompt became argparse help text: {!r}".format(prompt))

    def test_hook_is_silent_when_the_cli_fails(self) -> None:
        result = self.run_hook({"prompt": "booking"}, {"MEE_KNOW_BIN": "/bin/false"})
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_hook_is_silent_on_garbage_input(self) -> None:
        for payload in ("not json at all", "", "{}"):
            result = self.run_hook(payload)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "", "output for input {!r}".format(payload))

    def test_hook_caps_its_own_output_on_line_boundaries(self) -> None:
        long_block = "\n".join("line number {}".format(number) for number in range(4000))
        saved = os.environ.get("MEE_KNOW_MAX_BYTES")
        os.environ["MEE_KNOW_MAX_BYTES"] = "2000"
        try:
            capped = self.module.cap_text(long_block)
        finally:
            if saved is None:
                os.environ.pop("MEE_KNOW_MAX_BYTES", None)
            else:
                os.environ["MEE_KNOW_MAX_BYTES"] = saved
        self.assertLessEqual(len(capped.encode("utf-8")), 2000)
        self.assertIn("MEE_KNOW_MAX_BYTES", capped)
        self.assertTrue(capped.splitlines()[-1].startswith("... [mee-know: block cut"),
                        capped[-80:])
        for line in capped.splitlines()[:-1]:
            self.assertRegex(line, r"^line number \d+$", "the cut split a line: {!r}".format(line))

    def test_the_hook_never_prints_more_than_the_engine_budget(self) -> None:
        result = self.run_hook({"prompt": "booking deposit"}, {"MEE_KNOW_MAX_BYTES": "2500"})
        context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertLessEqual(len(context.encode("utf-8")), 2500, len(context.encode("utf-8")))


class AdapterTest(support.Case):
    """Every adapter ends the options before the prompt, and the Stop hook stays out."""

    ADAPTERS = [
        "hooks/claude-code/kb-context.py",
        "hooks/codex/kb-context.py",
        "hooks/claude-code/controlla-simili.py",
        "hooks/opencode/v1/mee-know-context.js",
        "hooks/opencode/v2/index.js",
        "hooks/dsh/index.js",
    ]

    def test_every_adapter_passes_double_dash(self) -> None:
        for name in self.ADAPTERS:
            text = (ROOT / name).read_text(encoding="utf-8")
            separated = ('"context", "--"' in text) or ('"conflicts", "--"' in text)
            self.assertTrue(separated,
                            "{} does not separate the prompt with '--'".format(name))

    def test_installer_does_not_touch_the_optional_hook(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import install  # noqa: PLC0415

        listed = [source for _marker, files in install.MANIFEST.values() for source, _dest in files]
        self.assertFalse([name for name in listed if "optional" in name or "cattura" in name],
                         listed)
        self.assertTrue((ROOT / "hooks" / "optional" / "cattura-note.py").is_file())

    def test_the_egress_is_documented(self) -> None:
        readme = (HOOKS / "README.md").read_text(encoding="utf-8")
        self.assertIn("optional", readme.lower())
        self.assertIn("api.groq.com", readme)
        for name in ("README.md", "SECURITY.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("Groq", text, "{} does not mention the only egress".format(name))

    def test_the_stop_hook_keeps_no_secret_in_the_source(self) -> None:
        text = (HOOKS / "optional" / "cattura-note.py").read_text(encoding="utf-8")
        self.assertNotIn("gsk_", text)
        self.assertIn("GROQ_API_KEY", text)
        self.assertIn("GROQ_KEY_FILE", text)
        self.assertIn("MEE_KNOW_DIR is not set", text)


if __name__ == "__main__":
    unittest.main()
