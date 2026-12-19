#!/usr/bin/env python3
"""How many known questions find their note, with words only and with local embeddings.

Usage: python3 scripts/misura-precisione.py [file.tsv]
One line per test: question<TAB>expected-note-name
(default: ~/.config/mee-know/prove.tsv). Prints the first file found per
backend and the count of first-place hits.
"""
import os, subprocess, sys
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / "bin" / "mee-know"
FILE = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.home() / ".config" / "mee-know" / "prove.tsv"

def prima_nota(domanda: str, backend: str) -> str:
    env = dict(os.environ, MEE_KNOW_BACKEND=backend)
    r = subprocess.run([sys.executable, str(CLI), "search", domanda], capture_output=True, text=True, env=env)
    for riga in r.stdout.splitlines():
        if ":" in riga and not riga.startswith("mee-know:"):
            return riga.split(":", 1)[0].replace(".md", "")
    return ""

prove = []
for riga in FILE.read_text(encoding="utf-8").splitlines():
    if not riga.strip() or riga.startswith("#"):
        continue
    domanda, attesa = riga.split("\t", 1)
    prove.append((domanda.strip(), attesa.strip().replace(".md", "")))

esiti = {"grep": 0, "semantic": 0}
for domanda, attesa in prove:
    riga = [f'"{domanda}"', f'expected={attesa}']
    for backend in esiti:
        trovata = prima_nota(domanda, backend)
        ok = trovata == attesa
        esiti[backend] += int(ok)
        riga.append(f'{backend}={"OK" if ok else trovata or "-"}')
    print(" | ".join(riga))
print(f"RESULT grep={esiti['grep']}/{len(prove)} semantic={esiti['semantic']}/{len(prove)}")
