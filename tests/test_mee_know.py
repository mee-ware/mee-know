#!/usr/bin/env python3
"""Prove di mee-know v0.2 (CONTRACT.md).

Solo libreria standard: unittest, tempfile, subprocess. Niente rete: il motore
e' grep sui file, non chiama servizi.

Si lancia dalla radice del repo: python3 -m unittest -v tests.test_mee_know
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
title: Prenotazione senza righe
description: cosa mostrare quando una prenotazione non ha righe
aliases: [prenotazione vuota, empty state]
---

# Prenotazione senza righe

Quando non c'e' niente la pagina dice cosa fare: nessuna riga, un bottone.
La caparra si mostra solo se la prenotazione ha una data.
"""

NOTE_PAYMENTS = """---
title: Rimborsi
description: come funziona il rimborso
aliases: [rimborso, rimborsi]
---

# Rimborsi

Un rimborso totale cancella la caparra e manda un avviso al locale.
"""

NOTE_CACHE = """---
title: Cache
description: scadenze della cache
aliases: [cache, ttl]
---

# Cache

La cache ha un ttl di cinque minuti e si invalida dopo un salvataggio.
"""

STATUS = """# Stato

## 2026-12-12 - In corso

- Riscrittura di mee-know v0.2.

## 2026-12-11 - Fatto

- Prove verdi sul motore.

## 2026-12-10 - Sezione tre

- SEZIONE-TRE-VECCHIA non deve comparire nel contesto.
"""

# Parole che, nel contratto, un motore onesto usa per dire "non ho trovato
# niente". Il controllo e' volutamente largo: qui conta che il messaggio
# esista, non la sua forma.
EMPTY_WORDS = ("vuot", "nessun", "niente", "no note", "no result", "empty")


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
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # -- aiuti ---------------------------------------------------------

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        self.assertTrue(BIN.exists(), f"manca il motore: {BIN}")
        return subprocess.run(
            [PY, str(BIN), *args],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=60,
            cwd=str(ROOT),
        )

    def context(self, query: str = "caparra prenotazione", *extra: str):
        return self.run_cli("context", query, *extra)

    def state_file(self) -> pathlib.Path:
        return self.state / "dove-siamo.json"

    def read_state(self) -> dict:
        path = self.state_file()
        self.assertTrue(path.exists(), f"manca lo stato: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def both(self, result: subprocess.CompletedProcess[str]) -> str:
        return (result.stdout or "") + (result.stderr or "")

    # -- 1. context: porta, stato, risultati ---------------------------

    def test_01_context_has_gateway_status_and_results(self) -> None:
        result = self.context()
        out = result.stdout
        self.assertEqual(result.returncode, 0, self.both(result))

        # Porta d'ingresso: la prima riga del blocco si presenta come mee-know.
        first = next((line for line in out.splitlines() if line.strip()), "")
        self.assertIn("mee-know", first.lower(), f"prima riga (porta): {first!r}")
        self.assertIn("porta", first.lower(), f"prima riga (porta): {first!r}")

        # La mappa viene dal frontmatter: filename · title — description.
        self.assertIn("Prenotazione senza righe", out)

        # Sezione di stato: le prime 2 sezioni di STATUS, la terza no.
        self.assertIn("STATO", out)
        self.assertIn("In corso", out)
        self.assertIn("Prove verdi", out)
        self.assertNotIn("SEZIONE-TRE-VECCHIA", out)

        # Risultati: il file che parla della caparra compare, con percorso e riga.
        self.assertIn("RISULTATI", out)
        self.assertIn("booking-empty-state.md", out)

    # -- 2. seconda chiamata: stesso blocco ----------------------------

    def test_02_second_call_reuses_the_block(self) -> None:
        first = self.context("caparra prenotazione", "--json")
        self.assertEqual(first.returncode, 0, self.both(first))
        one = json.loads(first.stdout)
        self.assertTrue(self.state_file().exists())
        state = self.read_state()
        self.assertEqual(set(state) & {"area", "mtime", "blocco"}, {"area", "mtime", "blocco"})

        second = self.context("caparra prenotazione", "--json")
        self.assertEqual(second.returncode, 0, self.both(second))
        two = json.loads(second.stdout)
        self.assertEqual(two["blocco"], one["blocco"], "il blocco riusato deve essere identico")
        self.assertNotEqual(
            one.get("decisione"),
            two.get("decisione"),
            "seconda chiamata: la decisione deve distinguere riuso da ricerca",
        )

        # Anche il testo stampato senza --json resta lo stesso blocco.
        plain1 = self.context("caparra prenotazione")
        plain2 = self.context("caparra prenotazione")
        self.assertEqual(plain1.returncode, 0, self.both(plain1))
        self.assertEqual(plain2.returncode, 0, self.both(plain2))
        self.assertEqual(plain2.stdout, plain1.stdout, "il blocco riusato deve essere identico")

    # -- 2b. domanda diversa, stessa area: cerca di nuovo --------------

    def test_02b_different_question_searches_again(self) -> None:
        first = self.context("caparra prenotazione", "--json")
        self.assertEqual(first.returncode, 0, self.both(first))
        self.assertEqual(json.loads(first.stdout)["decisione"], "ricerca")
        second = self.context("colori contrasto pannello", "--json")
        self.assertEqual(second.returncode, 0, self.both(second))
        self.assertEqual(
            json.loads(second.stdout)["decisione"], "ricerca",
            "domanda diversa nella stessa area: non deve riusare il blocco",
        )

    # -- 3. tocco di una nota: cerca di nuovo --------------------------

    def test_03_touching_a_note_triggers_search(self) -> None:
        self.assertEqual(self.context().returncode, 0)
        before = self.read_state()
        note = self.memory / "cache-ttl.md"
        later = time.time() + 30
        os.utime(note, (later, later))  # il tocco, senza cambiarne il testo
        result = self.context()
        self.assertEqual(result.returncode, 0, self.both(result))
        after = self.read_state()
        self.assertNotEqual(
            before.get("mtime"),
            after.get("mtime"),
            "mtime della nota toccata non ha fatto cercare di nuovo",
        )
        self.assertIn("booking-empty-state.md", result.stdout)

    # -- 4. --json: decisione, area, blocco ----------------------------

    def test_04_json_has_decision_area_and_block(self) -> None:
        result = self.context("caparra prenotazione", "--json")
        self.assertEqual(result.returncode, 0, self.both(result))
        data = json.loads(result.stdout)
        for key in ("decisione", "area", "blocco"):
            self.assertIn(key, data, f"campo mancante nel --json: {key}")
        self.assertIsInstance(data["blocco"], str)
        self.assertTrue(data["blocco"].strip(), "blocco vuoto")
        self.assertIsInstance(data["area"], str)
        self.assertIn("In corso", data["blocco"])

    # -- 5. search -----------------------------------------------------

    def test_05_search_finds_the_word(self) -> None:
        result = self.run_cli("search", "caparra")
        self.assertEqual(result.returncode, 0, self.both(result))
        self.assertIn("caparra", result.stdout.lower())

    # -- 6. gate: 2, mark, 0 -------------------------------------------

    def test_06_gate_blocks_until_mark(self) -> None:
        blocked = self.run_cli("gate", "--session", "prova")
        self.assertEqual(blocked.returncode, 2, self.both(blocked))
        self.assertTrue(self.both(blocked).strip(), "il gate deve dire perche' blocca")
        marked = self.run_cli("mark", "--session", "prova")
        self.assertEqual(marked.returncode, 0, self.both(marked))
        allowed = self.run_cli("gate", "--session", "prova")
        self.assertEqual(allowed.returncode, 0, self.both(allowed))

    # -- 7. cartella vuota: esce 0 e lo dice ---------------------------

    def test_07_empty_folder_exits_zero_and_says_so(self) -> None:
        empty = self.base / "vuota"
        empty.mkdir()
        self.env["MEE_KNOW_DIR"] = str(empty)
        result = self.context("qualsiasi cosa")
        self.assertEqual(result.returncode, 0, self.both(result))
        out = self.both(result)
        # La cartella vuota si legge nella porta...
        self.assertTrue(any(word in out.lower() for word in EMPTY_WORDS), f"porta muta: {out!r}")
        # ...e la sezione RISULTATI lo dice lei, non solo la mappa.
        self.assertIn("--- RISULTATI", out)
        results = out.split("--- RISULTATI", 1)[1].lower()
        self.assertTrue(any(word in results for word in EMPTY_WORDS), f"risultati muti: {results!r}")

    # -- 8. nessun percorso privato nell'output ------------------------

    def test_08_no_private_paths_in_output(self) -> None:
        calls = [
            ("context", "caparra prenotazione"),
            ("context", "caparra prenotazione", "--json"),
            ("search", "caparra"),
            ("gate", "--session", "prova"),
            ("mark", "--session", "prova"),
            ("status",),
        ]
        for args in calls:
            result = self.run_cli(*args)
            self.assertNotIn(
                "/Users/", self.both(result), f"percorso privato in mee-know {' '.join(args)}"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
