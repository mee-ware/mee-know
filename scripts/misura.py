#!/usr/bin/env python3
"""What one question costs: injected block versus the whole base, in tokens and time.

Usage: python3 scripts/misura.py ["question"]
Reads the notes folder from MEE_KNOW_DIR (or ~/.config/mee-know/env).
"""
import os
import subprocess
import sys
import time
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / "bin" / "mee-know"
Q = sys.argv[1] if len(sys.argv) > 1 else "how do I make the importer universal?"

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
print(f"question: {Q}")
print(f"notes in the base: {n}")
print(f"injected block: {blocco} characters (~{blocco//4} tokens)")
print(f"whole base:      {base} characters (~{base//4} tokens)")
print(f"share: {100*blocco/max(base,1):.1f}% of the base, time {ms} ms")
