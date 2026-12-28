#!/usr/bin/env python3
"""Stop hook: turn a finished exchange into notes in the knowledge base.

OPTIONAL, AND IT IS THE ONLY PART OF MEE-KNOW THAT LEAVES YOUR MACHINE.

This hook takes the last user message and the last assistant reply from the
transcript and sends both to the Groq API (``api.groq.com``, model
``openai/gpt-oss-120b``) to decide whether there is a durable fact, rule,
decision or procedure worth keeping. It is not installed by the installers and
it is not needed by the engine: run it only if you accept that egress.

Configuration (no default paths, no hidden files):

    GROQ_API_KEY   required, or
    GROQ_KEY_FILE  a file holding the key (default: ~/.config/mee-know/groq.key)
    MEE_KNOW_DIR   where the notes are written (required)

It never blocks and never raises: if anything goes wrong the turn ends as it
would have. Standard library only.

Install: copy it to ~/.claude/hooks/cattura-note.py yourself (see hooks/README.md).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import sys
import time
import urllib.request

MODELLO = "openai/gpt-oss-120b"
API = "https://api.groq.com/openai/v1/chat/completions"
MAX_CHARS = 7000
TIMEOUT = 25
MAX_NOTE = 2
KEY_FILE = "~/.config/mee-know/groq.key"

PROMPT = """Sei il redattore delle note di mee-know. Ricevi l'ultima domanda del titolare e l'ultima risposta del bot da una chat di lavoro.
Estrai SOLO cio' che vale per il futuro: una regola, una decisione, un fatto verificato, un indirizzo o comando provato, una procedura riusabile, un difetto trovato e come si corregge.
NON estrarre: chiacchiere, saluti, domande senza risposta, ipotesi, programmi per dopo, dettagli di una singola modifica passeggera.
Se non c'e' niente di nuovo e durabile, rispondi {"note":[]}.
Altrimenti rispondi SOLO con JSON: {"note":[{"name":"nome-corto-in-minuscolo-con-trattini","description":"una riga con le parole con cui la si cerchera'","body":"testo della nota, 3-12 righe, in italiano, con i fatti e i numeri esatti"}]}.
Massimo 2 note. Mai segreti nel testo: scrivi solo l'etichetta nel caveau. Non inventare: usa solo cio' che sta nella chat."""


def memoria_dir() -> pathlib.Path:
    raw = os.environ.get("MEE_KNOW_DIR", "").strip()
    if not raw:
        raise RuntimeError("MEE_KNOW_DIR is not set: refusing to guess where the notes live")
    return pathlib.Path(os.path.expanduser(raw))


def stato_dir() -> pathlib.Path:
    base = os.environ.get("MEE_KNOW_STATE", "") or os.path.expanduser("~/.local/state/mee-know")
    d = pathlib.Path(base) / "cattura-note"
    d.mkdir(parents=True, exist_ok=True)
    return d


def testo_di(contenuto) -> str:
    if isinstance(contenuto, str):
        return contenuto.strip()
    if isinstance(contenuto, list):
        pezzi = []
        for b in contenuto:
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str):
                pezzi.append(b["text"])
        return "\n".join(pezzi).strip()
    return ""


def ultima_coppia(transcript_path: str) -> tuple[str, str]:
    """Ultimo messaggio vero del titolare e ultima risposta di testo del bot."""
    utente, assistente = "", ""
    try:
        with open(transcript_path, encoding="utf-8", errors="replace") as f:
            for riga in f:
                riga = riga.strip()
                if not riga:
                    continue
                try:
                    v = json.loads(riga)
                except ValueError:
                    continue
                msg = v.get("message") if isinstance(v, dict) else None
                if not isinstance(msg, dict):
                    continue
                ruolo = msg.get("role")
                testo = testo_di(msg.get("content"))
                if ruolo == "user" and testo and not testo.startswith("[harness]"):
                    utente, assistente = testo, ""
                elif ruolo == "assistant" and testo:
                    assistente = testo
    except OSError:
        pass
    return utente, assistente


def credenziale() -> str:
    """The Groq key: GROQ_API_KEY first, then GROQ_KEY_FILE (never a guessed path)."""
    direct = os.environ.get("GROQ_API_KEY", "").strip()
    if direct:
        return direct
    path = os.environ.get("GROQ_KEY_FILE", KEY_FILE)
    try:
        return pathlib.Path(os.path.expanduser(path)).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def chiama_modello(utente: str, assistente: str) -> list[dict]:
    g = credenziale()
    if not g:
        return []
    corpo = {
        "model": MODELLO,
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": ("DOMANDA:\n" + utente + "\n\nRISPOSTA:\n" + assistente)[:MAX_CHARS]},
        ],
        "response_format": {"type": "json_object"},
        "reasoning_effort": "low",
        "max_tokens": 1200,
        "temperature": 0.2,
    }
    req = urllib.request.Request(API, json.dumps(corpo).encode(), {
        "Authorization": "Bearer " + g, "Content-Type": "application/json",
        "User-Agent": "mee-know/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            dati = json.loads(r.read().decode("utf-8", "replace"))
        testo = ((dati.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        uscita = json.loads(testo)
    except Exception:
        return []
    note = uscita.get("note") if isinstance(uscita, dict) else None
    return [n for n in (note or []) if isinstance(n, dict)][:MAX_NOTE]


def slug(nome: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(nome or "").lower()).strip("-")
    return s[:60]


def parole(testo: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{4,}", str(testo or "").lower())}


def simile(nome: str, description: str, cartella: pathlib.Path) -> bool:
    mie = parole(nome.replace("-", " ") + " " + description)
    if not mie:
        return False
    for p in cartella.glob("*.md"):
        try:
            testa = p.read_text(encoding="utf-8", errors="replace")[:600].lower()
        except OSError:
            continue
        altre = parole(testa)
        if altre and len(mie & altre) / len(mie) >= 0.7:
            return True
    return False


def scrivi_nota(n: dict, cartella: pathlib.Path, oggi: str) -> str | None:
    nome = slug(n.get("name") or n.get("description") or "")
    descrizione = str(n.get("description") or "").strip().replace('"', "'")[:200]
    corpo = str(n.get("body") or "").strip()
    if not nome or not descrizione or len(corpo) < 40:
        return None
    if (cartella / (nome + ".md")).exists() or simile(nome, descrizione, cartella):
        return None
    testo = (
        f"---\nname: {nome}\ndescription: \"{descrizione}\"\n"
        f"metadata:\n  node_type: memory\n  cattura: automatica\n  data: {oggi}\n---\n"
        f"{corpo}\n\nFonte: chat del {oggi}, nota scritta in automatico a fine turno.\n"
    )
    (cartella / (nome + ".md")).write_text(testo, encoding="utf-8")
    return nome


def main() -> int:
    try:
        evento = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        return 0
    try:
        sid = re.sub(r"[^A-Za-z0-9_-]", "", str(evento.get("session_id") or "")) or "sconosciuta"
        tp = str(evento.get("transcript_path") or "")
        if not tp and not (evento.get("utente") and evento.get("assistente")):
            return 0
        utente = str(evento.get("utente") or "")
        assistente = str(evento.get("assistente") or "")
        if not (utente and assistente):
            utente, assistente = ultima_coppia(tp)
        if len(utente) + len(assistente) < 120 or not assistente:
            return 0
        firma = hashlib.sha1((utente + "\x00" + assistente).encode("utf-8", "replace")).hexdigest()
        file_stato = stato_dir() / (sid + ".json")
        try:
            if json.loads(file_stato.read_text()).get("firma") == firma:
                return 0
        except Exception:
            pass
        file_stato.write_text(json.dumps({"firma": firma, "ts": time.time()}))
        oggi = time.strftime("%Y-%m-%d")
        cartella = memoria_dir()
        cartella.mkdir(parents=True, exist_ok=True)
        nomi = []
        for n in chiama_modello(utente, assistente):
            nome = scrivi_nota(n, cartella, oggi)
            if nome:
                nomi.append(nome)
        try:
            log = os.path.expanduser("~/.config/mee-know/cattura-note.log")
            with open(log, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": time.time(), "sid": sid, "note": nomi}) + "\n")
        except OSError:
            pass
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
