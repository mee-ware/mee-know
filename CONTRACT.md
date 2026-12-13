# mee-know v0.2 — contratto di lavoro

Prodotto: una knowledge base proattiva per agenti di codice. Markdown in
ingresso; prima che il modello risponda, mee-know mette nel contesto la porta
d'ingresso, lo stato e i risultati della ricerca. Se l'area e la base non sono
cambiate, riusa il blocco. Nessun LLM per la ricerca. Il blocco (gate) e'
opzionale.

## Struttura

    bin/mee-know            CLI, Python 3.10+, sola libreria standard
    hooks/claude-code/      gancio UserPromptSubmit (Python)
    hooks/codex/            stesso gancio, percorso Codex
    hooks/opencode/         plugin (JS)
    hooks/dsh/              plugin (JS)
    tests/                  unittest, cartelle temporanee, niente rete
    examples/memory/        5 note finte
    examples/STATUS.md      stato finto
    scripts/install.sh      copia i ganci nei posti giusti, con backup
    scripts/check.sh        audit: niente segreti/percorsi privati; lancia le prove

## Configurazione (variabili d'ambiente)

    MEE_KNOW_DIR=./memory
    MEE_KNOW_STATUS=./STATUS.md          (opzionale)
    MEE_KNOW_STATE=~/.local/state/mee-know
    MEE_KNOW_AREAS=                      (lista separata da virgole; default: sottocartelle)
    MEE_KNOW_MAX_AGE_DAYS=7
    MEE_KNOW_BACKEND=grep                (default; agentmemory opzionale, fuori da questa v0.2)

## Comandi

    mee-know context "<domanda>" [--json]
      stampa: porta d'ingresso + prime 2 sezioni di STATUS + risultati grep (max 6 file)
      salva {area, mtime, blocco} in STATE/dove-siamo.json
      riusa se area e mtime della cartella sono gli stessi; altrimenti cerca
      non blocca mai; esce sempre 0

    mee-know search "<query>"
    mee-know gate [--session S]     esce 2 se non si e' cercato (opzionale)
    mee-know prompt | mark | status

## Formato di `context` (porta generata, non un file)

    # mee-know — porta d'ingresso
    Regole: non inventare; se il fatto non e' qui, dillo; cita il file e la data; dati dei clienti fuori.
    Aree: booking, auth, payments
    Mappa: booking-empty-state.md · Booking widget empty state — ...
    Area: booking. Consultata: 12/12 18:05.

    --- STATO (prime 2 sezioni di MEE_KNOW_STATUS) ---

    --- RISULTATI (fino a 6 file, con percorso e riga) ---

- La mappa elenca fino a 20 note: `filename · title — description` dal frontmatter.
- Area da MEE_KNOW_AREAS o dalle sottocartelle; se la domanda nomina un'area, usa quella; altrimenti tieni l'ultima dello stato.
- Se non c'e' stato, la riga STATO si omette.

- `--json`: {"decisione": "ricerca"|"riuso"|"errore", "area": "...", "blocco": "...", "results": [...]}
- `MEE_KNOW_MAX_AGE_DAYS`: un blocco salvato piu' vecchio di N giorni si ricera (0 = mai).

## Regole

- Niente LLM, niente rete per default.
- Niente segreti, niente percorsi assoluti tipo /Users/..., niente dati di clienti nel repo.
- Gli esempi sono finti.
- Il gate e' opzionale: il default e' `context`, che non blocca.
- I ganci sono sottili: chiamano `bin/mee-know context`.

## Confini di scrittura (un agente per cartella)

- bin/            -> motore
- hooks/          -> ganci
- tests/          -> prove
- README.md, examples/, CREDITS.md, SECURITY.md -> documenti
- scripts/, .gitignore -> confezione
- REVIEW.md (solo report) -> revisore
