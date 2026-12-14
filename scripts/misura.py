#!/usr/bin/env python3
"""Quanto costa una domanda: blocco iniettato contro base intera, in token e in tempo.

Uso: python3 scripts/misura.py ["domanda"]
Legge la cartella note da MEE_KNOW_DIR (o da ~/.config/mee-know/env).
"""
import os, subprocess, sys, time
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / "bin" / "mee-know"
Q = sys.argv[1] if len(sys.argv) > 1 else "come rendo universale l'importatore wordpress"

def env_dir() -> Path:
    d = os.environ.get("MEE_KNOW_DIR", "").strip()
    if not d:
        f = Path.home() / ".config" / "mee-know" / "env"
        if f.exists():
            for riga in f.read_text(encoding="utf-8").splitlines():
                if riga.startswith("MEE_KNOW_DIR="):
                    d = riga.split("=", 1)[1].strip().strip('"')
    return Path(d or "./memory").expanduser()

t0 = time.time()
out = subprocess.run([sys.executable, str(CLI), "context", Q], capture_output=True, text=True).stdout
ms = int((time.time() - t0) * 1000)
base = 0
n = 0
for p in env_dir().rglob("*.md"):
    try:
        base += len(p.read_text(encoding="utf-8"))
        n += 1
    except OSError:
        pass
blocco = len(out)
print(f"domanda: {Q}")
print(f"note nella base: {n}")
print(f"blocco iniettato: {blocco} caratteri (~{blocco//4} token)")
print(f"base intera:      {base} caratteri (~{base//4} token)")
print(f"quota: {100*blocco/max(base,1):.1f}% della base, tempo {ms} ms")
