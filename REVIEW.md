# REVIEW — audit di pubblicazione (task-6)

Revisore: `revisore`. Data: 12/12/2026, ore 18:40. Repo: `mee-know` (v0.2).
Nota: durante l'audit i file sono stati modificati da altri agenti (README 18:37,
`bin/mee-know` 18:35, CONTRACT/hooks 18:33). Questo report vale per lo stato
osservato alle 18:40; se qualcuno ha toccato ancora, i controlli 3 e 4 vanno
rifatti (comandi sotto, si rifanno in un minuto).

## Esito

**PUBBLICABILE quanto al contenuto. NO quanto allo stato attuale del repo:
2 bloccanti meccanici da chiudere prima del push** (URL del clone, worktree non
committato). Nessun segreto, nessun percorso privato, nessun dato di cliente.

## Problemi bloccanti

1. **URL del clone finto.** `README.md:95` manda a
   `https://github.com/your-org/mee-know.git`. Il repo non ha nemmeno un remote
   (`git remote -v` vuoto). Va messo l'URL vero prima di pubblicare, altrimenti
   la prima riga dell'installazione non funziona.
2. **La v0.2 non e' committata.** Esiste un solo commit ("Initial mee-know
   scaffold", la v0.1). In git: `hooks/`, `scripts/`, `tests/`, `hooks/README.md`
   sono untracked; `examples/memory/` e' mezzo staged; la cancellazione di
   `hooks/opencode/mee-know-gate.js` e' nel worktree ma non staged; `bin/mee-know`
   ha modifiche non staged. Chi pusha HEAD pubblica la v0.1, chi fa `git add -A`
   pubblica anche `CONTRACT.md` (vedi sotto). Prima del push: `git add` esplicito
   dei file da pubblicare, commit, verifica con `git ls-tree -r HEAD --name-only`.

## Da decidere prima di pubblicare (non bloccante: e' nel contratto)

- **Il riuso non guarda la domanda.** `context` riusa il blocco se l'area e la
  mtime sono le stesse (`bin/mee-know:455-459`); ma l'area "pianificata" e'
  quella nominata nella domanda oppure l'ultima salvata, quindi in pratica conta
  solo la mtime. Risultato: la seconda domanda sullo stesso argomento riceve i
  RISULTATI della domanda precedente. Provato: dopo `context "prenotazioni:
  booking senza disponibilita"`, la domanda `context "colori contrasto
  pannello"` risponde `{"decisione":"riuso","area":"prenotazioni"}` senza
  `results`, con il blocco di prima. README ("Il riuso") e CONTRACT lo dicono
  ("restituisce subito il blocco di prima"), ma "Limiti onesti" non avverte che
  i risultati possono essere di un'altra domanda. Con i ganci, che chiamano
  `context` a ogni messaggio, e' il caso normale, non l'eccezione. O si dice nei
  limiti, o il riuso include la domanda nella chiave (es. hash della domanda).
- **Il gate non si apre con `context`.** `context` esegue la ricerca ma non segna
  la sessione "ready": servono `search` o `mark` (`bin/mee-know:509, 537`).
  Provato: `context` poi `gate` esce 2; `search` poi `gate` esce 0. Il gancio
  OpenCode del gate e' stato rimosso (bene, vedi sotto), quindi oggi non e'
  un blocco; ma il README dice "un gancio puo' bloccare finche' l'agente non ha
  cercato" e il gancio documentato non apre mai il gate. Meglio dirlo.

## Problemi minori (documentazione)

1. `hooks/README.md:28`: "If you copy a hook instead of using the checkout, step
   2 becomes `$HOME/bin/mee-know`" vale per i due ganci Python. Per i ganci JS
   copiati la ricerca relativa e' `~/.config/bin/mee-know` (OpenCode) e
   `~/.dsh/bin/mee-know` (DSH). Vero solo se si usa `MEE_KNOW_BIN`/`PATH`, che
   infatti e' quello che dice `install.sh`.
2. `README.md:11` e `:91`: "nessuna dipendenza oltre Python 3.10" / "Requisiti:
   Python 3.10. Nient'altro". I ganci OpenCode e DSH sono JS e girano nel Node
   dell'agente: nessun pacchetto npm, ma un runtime Node ci vuole. Precisare
   "la CLI richiede solo Python; i ganci JS girano nel Node dell'agente".
   Inoltre il codice gira anche su Python 3.9.6 (qui le 8 prove sono verdi su
   3.9.6): il minimo dichiarato e' piu' alto del necessario, non un difetto.
3. `README.md` tabella comandi: `search`, `gate`, `prompt`, `mark`, `status`
   accettano `--session` e `gate` anche `--tool`, che il README non nomina
   (CONTRACT nomina `--session` solo per `gate`). Facoltativo documentarli.
4. `CONTRACT.md:56` (interno): "altrimenti tieni l'ultima dello stato"; il codice
   ora usa l'area **con piu' risultati** e lo dice il README (`README.md:68-70`).
   Allineare il CONTRACT o e' l'unico documento che resta indietro.
5. `README.md` esempio di output: e' dichiarato "risposta accorciata", ma le
   righe dei risultati non sono quelle vere della stessa domanda (la prima vera
   e' `design/spazi-e-colori.md:10`, nell'esempio e'
   `prenotazioni/senza-disponibilita.md:9`). Se resta "accorciata" va bene;
   meglio rigenerarla da una esecuzione vera per non doverla spiegare.
6. esempio di output (`README.md:45-65`): la mappa mostra 2 note su 5 e lo STATO 1 sezione
   su 2 (il codice ne stampa 2). Coperto da "risposta accorciata", segnalato
   per completezza.
7. `.gitignore` ignora lo stato solo se sta in `.local/` o `.mee-know/`: se un
   utente punta `MEE_KNOW_STATE` alla radice del repo, `dove-siamo.json` resta
   untracked. Non serve altro (lo stato non e' nel repo).

## Cose gia' a posto (verificate)

- **Segreti e percorsi privati** — cercati nel worktree e in tutta la storia
  git (`/Users/`, `sk-`, `ghp_`, `password`, `api_key`, `github_pat_`, `nvapi-`,
  `/home/`, email): nessun segreto, nessun percorso reale, nessun dato di
  cliente. Le uniche righe che contengono i pattern sono i **testi dei
  controlli stessi** (`scripts/check.sh:12-17`, `SECURITY.md:36`,
  `tests/test_mee_know.py:264` che *vieta* `/Users/`, `CONTRACT.md:65` che lo
  vieta, `README.md:17` dove "token" e' prosa, `.gitignore:7` `*.secret`,
  `examples/memory/regole/niente-dati-veri.md:12` che li vieta).
- `gitleaks dir . --redact --no-banner` → `no leaks found`.
- **Storia git pulita**: un solo commit (v0.1 scaffold), nessun segreto.
- **Nomi di clienti**: nessuno (cerco anche `Dall'Oste`, Scicchitano,
  srwebdemo, Le Vigne, Pecora Nera). Gli esempi sono inventati.
- **il gate non e' piu' installato dal default**: `hooks/opencode/mee-know-gate.js`
  e' stato tolto dal worktree e `hooks/README.md` non lo promette piu'. La
  contraddizione "il gate e' opzionale ma `install.sh` lo copia" e' chiusa, a
  patto di **committare la cancellazione** (e' in HEAD, vedi bloccante 2).

## Controlli eseguiti (esito esatto)

### 3. `context` sugli esempi

Stato pulito (`MEE_KNOW_STATE` nuova):

```
MEE_KNOW_DIR=examples/memory MEE_KNOW_STATUS=examples/STATUS.md \
MEE_KNOW_STATE=/tmp/rs4 bin/mee-know context "booking senza disponibilita" --json
```

Esito: `decisione: ricerca`, `area: prenotazioni`, `blocco` non vuoto (2089
caratteri), `results` 6 righe. Area diversa da `.`: **OK**. Campi
`decisione`/`area`/`blocco`: **OK** (e `results`).

Con `/tmp/review-state` (gia' popolata da una prima esecuzione, come da
comando del compito): esce `{"decisione":"riuso","area":"design"}`. Non e' un
errore della prova: e' il riuso che restituisce il blocco precedente (vedi
"Da decidere"). Non ho trovato una parola della domanda che nomini un'area,
quindi l'area viene dai risultati; con lo stato vecchio resta quella salvata.

### 4. `bash scripts/check.sh`

```
test_01 ... ok   test_02 ... ok   test_03 ... ok   test_04 ... ok
test_05 ... ok   test_06 ... ok   test_07 ... ok   test_08 ... ok
Ran 8 tests in 0.711s
OK
EXIT=0
```

Nessuna riga di segreti/percorsi stampata: il grep del controllo non ha trovato
niente. Esito: **VERDE**.

Altro provato a mano: gancio Claude Code sull'esempio (`echo '{"prompt":"caparra
prenotazione"}' | ... python3 hooks/claude-code/kb-context.py`) stampa
`hookSpecificOutput.additionalContext` non vuoto; `context` su cartella vuota
esce 0; `status` legge 5 note e 3 aree.

### 5. README vs codice — divergenze

Nessuna divergenza sostanziale su comandi, variabili e campi JSON dopo le
correzioni di questa sera: `context --json` = `{decisione, area, blocco,
results}` (README e CONTRACT d'accordo; su `riuso` manca `results`, su `errore`
c'e' `error`), variabili e default combaciano (`MEE_KNOW_DIR`, `_STATUS`,
`_STATE`, `_AREAS`, `_MAX_AGE_DAYS`, `_BACKEND`, `_BIN`), install copia le
quattro cartelle dette dal README, la mappa e' max 20, risultati max 6, stato
prime 2 sezioni. Restano solo i punti "minori" 1-7 sopra (di cui il 4 e' il
CONTRACT, interno).

## File che NON devono finire nel repo pubblico

- `CONTRACT.md` — contratto di lavoro interno fra gli agenti (compiti, confini di
  scrittura). Oggi e' untracked: non aggiungerlo.
- `REVIEW.md` — questo report.
- Nient'altro: `README.md`, `SECURITY.md`, `CREDITS.md`, `LICENSE`,
  `examples/` (dati finti), `hooks/`, `scripts/`, `tests/`, `bin/` sono
  pubblicabili. Lo stato locale (`.local/`, `.mee-know/`) e' gia' in
  `.gitignore`.

## Cosa manca per chiudere (in ordine)

1. Mettere l'URL vero del repo in `README.md:95` (o togliere il blocco `git
   clone` e dire "scarica lo zip").
2. `git add` esplicito di bin, hooks, scripts, tests, examples, README,
   SECURITY, CREDITS, LICENSE, .gitignore (NON CONTRACT.md, NON REVIEW.md),
   commit, poi `git ls-tree` per verificare cosa parte. Includere la
   cancellazione di `hooks/opencode/mee-know-gate.js`.
3. Decidere il punto sul riuso (una riga nei limiti, o chiave con la domanda) e
   allineare `CONTRACT.md` all'area "con piu' risultati" (anche se resta
   interno).
4. Rifare `bash scripts/check.sh` sull'ultimo commit e riportare l'esito.
