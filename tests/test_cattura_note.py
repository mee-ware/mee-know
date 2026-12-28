"""Tests for the OPTIONAL Stop hook (hooks/optional/cattura-note.py).

That hook is the only part of mee-know that sends anything off the machine, so
it lives outside the installed set; these tests still cover its note writing."""
import importlib.util
import json
import pathlib
import tempfile
import unittest

PERCORSO = pathlib.Path(__file__).resolve().parents[1] / "hooks" / "optional" / "cattura-note.py"
spec = importlib.util.spec_from_file_location("cattura_note", PERCORSO)
cn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cn)

NOTA = {"name": "Gancio X", "description": "gancio X comando Y",
        "body": "Il gancio X si lancia con il comando Y e scrive nella cartella Z. Regola verificata il 22/12/2026."}


class CatturaNote(unittest.TestCase):
    def test_coppia(self):
        with tempfile.TemporaryDirectory() as d:
            tp = pathlib.Path(d) / "t.jsonl"
            tp.write_text(
                json.dumps({"message": {"role": "user", "content": "Come si usa il gancio X?"}}) + "\n"
                + json.dumps({"message": {"role": "assistant", "content": [{"type": "text", "text": "Il gancio X usa Y."}]}}) + "\n",
                encoding="utf-8")
            u, a = cn.ultima_coppia(str(tp))
            self.assertEqual(u, "Come si usa il gancio X?")
            self.assertEqual(a, "Il gancio X usa Y.")

    def test_nota_scritta_una_volta(self):
        with tempfile.TemporaryDirectory() as d:
            c = pathlib.Path(d)
            self.assertEqual(cn.scrivi_nota(NOTA, c, "2026-12-22"), "gancio-x")
            testo = (c / "gancio-x.md").read_text(encoding="utf-8")
            self.assertIn("cattura: automatica", testo)
            self.assertIsNone(cn.scrivi_nota(NOTA, c, "2026-12-22"))

    def test_nota_troppo_corta_saltata(self):
        with tempfile.TemporaryDirectory() as d:
            c = pathlib.Path(d)
            self.assertIsNone(cn.scrivi_nota({"name": "x", "description": "y", "body": "corta"}, c, "2026-12-22"))


if __name__ == "__main__":
    unittest.main()
