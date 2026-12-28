#!/usr/bin/env python3
"""Stop hook for DSH: hand the last question/answer pair to cattura-note.py.

OPTIONAL: this is the wrapper for the optional Stop hook, which sends the last
exchange to the Groq API. It is not installed by the installers. It reads the
DSH session file (``session.v4.jsonl.zstd``, via ``zstd``) and passes the pair
to ``cattura-note.py`` next to it. Exits 0 silently on any problem: never blocks
the turn.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys


def testo_da(contenuto) -> str:
    if isinstance(contenuto, str):
        return contenuto.strip()
    if isinstance(contenuto, list):
        pezzi = []
        for b in contenuto:
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str):
                pezzi.append(b["text"])
        return "\n".join(pezzi).strip()
    return ""


def sessione_piu_recente(sid: str) -> str:
    base = pathlib.Path(os.path.expanduser("~/.dsh/sessions"))
    if not base.is_dir():
        return ""
    candidati = list(base.glob("**/session.v4.jsonl.zstd"))
    if sid:
        con_id = [p for p in candidati if sid in p.parent.name or sid in (p.parent.parent.name if p.parent.parent else "")]
        if con_id:
            candidati = con_id
    if not candidati:
        return ""
    return str(max(candidati, key=lambda p: p.stat().st_mtime))


def ultima_coppia(percorso: str) -> tuple[str, str]:
    utente, assistente = "", ""
    try:
        zstd = os.environ.get("ZSTD_BIN") or shutil.which("zstd") or "zstd"
        r = subprocess.run([zstd, "-dc", percorso], capture_output=True, text=True, timeout=20)
        for riga in (r.stdout or "").splitlines():
            try:
                v = json.loads(riga)
            except ValueError:
                continue
            tipo = v.get("type")
            dato = v.get("data") or {}
            if tipo == "user/message":
                t = testo_da(dato.get("content"))
                if t and not t.startswith("<system-reminder>"):
                    utente, assistente = t, ""
            elif tipo == "assistant/message":
                msg = dato.get("message") or {}
                t = testo_da(msg.get("content"))
                if t:
                    assistente = t
    except Exception:
        return "", ""
    return utente, assistente


def main() -> int:
    try:
        evento = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        return 0
    try:
        sid = str(evento.get("session_id") or "")
        percorso = sessione_piu_recente(sid)
        if not percorso:
            return 0
        utente, assistente = ultima_coppia(percorso)
        if not (utente and assistente):
            return 0
        gancio = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cattura-note.py")
        subprocess.run([sys.executable, gancio], input=json.dumps({"session_id": "dsh-" + (sid or "x"), "utente": utente, "assistente": assistente}),
                       capture_output=True, text=True, timeout=40)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
