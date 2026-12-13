# mee-know

## The system

mee-know is a system, not a library. It keeps your markdown notes on disk, searches them with grep in 1.0, no network and no key, and serves the matching text to the agents you already run. Hooks inside each agent inject a short block into context before the model answers.

```
local markdown notes
        |
        v
index that searches          (keyword today, local embeddings in 1.1)
        |
        v
hooks inside Claude Code, Codex, OpenCode, DeepSeek Harness
        |
        v
short block injected into context before the model responds
```

<img src="assets/mee-know-icon.png" width="96" alt="mee-know">

**Una knowledge base che si mette davanti al modello, non dietro.**

mee-know legge una cartella di note markdown e, prima che il modello risponda,
gli mette nel contesto tre cose: la porta d'ingresso (le regole, le aree, la
mappa delle note), lo stato del lavoro, e i pezzi di memoria che c'entrano con
la domanda. Se l'area e la cartella non sono cambiate, riusa lo stesso blocco e
non rifa' la ricerca.

Una CLI, quattro ganci, nessuna dipendenza oltre Python 3.10. Lo stesso blocco
va a Claude Code, Codex, OpenCode e DSH: la memoria e' una, i modelli sono
tanti. `context` lo costruisce al momento, just in time, e lo riusa finche'
niente cambia: niente precaricamento, niente token sprecati.

## Installa in un comando

```bash
git clone https://github.com/mee-ware/mee-know && cd mee-know
./installa.sh --dry-run     # vedi cosa tocca
./installa.sh --prova       # installa e verifica sulle note di esempio
```

Installa il comando in `~/bin` (o `~/.local/bin`) e, se trova le loro cartelle,
i ganci di Claude Code, Codex, OpenCode e DSH. Non sovrascrive niente senza una
`.bak`, non cancella niente, e ogni gancio e' opzionale. Poi punta le note con
`MEE_KNOW_DIR` e lo stato con `MEE_KNOW_STATUS`.


## Il problema

Aggiungere una regola a `CLAUDE.md` o `AGENTS.md` non e' memoria: e' un
suggerimento che il modello puo' leggere, annuire e ignorare. La paghi in
token, litighi con il modello, e lo stesso errore torna la settimana dopo.

Il problema vero e' un altro: il magazzino e' pieno, ma il modello non lo apre.
Riscrive la ruota, paga i token, e il modello dopo riparte da zero. mee-know e'
nato cosi': mettere il magazzino davanti al modello nel momento in cui decide,
una volta, uguale per tutti.

## Niente Notion

Le note sono file markdown in una cartella. Niente Notion, niente account,
niente SaaS, niente pagine da tenere allineate: si leggono con un editor, si
versionano con git, e la ricerca e' locale. Se un giorno il magazzino cresce
troppo per grep, si aggiunge un indice dietro (Agent Memory con Qwen in locale,
oppure un Postgres gratuito come Supabase, 500 MB) senza toccare le note.

## Cos'e' (e cosa non e')

E' un RAG, nel senso stretto: recupera le note e le mette nel contesto prima
che il modello risponda. Non e' un database, non e' un modello, non e' un'app
di note. L'architettura e' il misto **OKF + RAG**: le note markdown sono la
parte autorevole (Open Knowledge Format, Google Cloud, giugno 2026), la ricerca
e' la parte RAG. La v1.0 fa la parte lessicale; l'indice semantico e' opzionale.

La guida completa — caso M2 Pro, modelli locali (Qwen, MIMO, MTPLX), costi zero
e limiti — sta in [docs/GUIDA.md](docs/GUIDA.md).

- **Recupero:** grep sulle note (parole, non concetti), piu' la porta e lo
  stato. Niente vettori nella v1.0; l'indice semantico e' la strada dopo.
- **Aumento:** il blocco entra nel contesto del modello; il modello genera.
- **Just in time:** il blocco si costruisce alla domanda, non si precarica.
- **Git:** le note sono file markdown versionati; la storia e' nel repo.

## Come funziona

```
domanda utente
     |
     v
gancio (Claude Code / Codex / OpenCode / DSH)
     |
     v
mee-know context "<domanda>"
     |
     +-- porta d'ingresso   regole, aree, mappa delle note (max 20), area consultata
     +-- stato              prime 2 sezioni di STATUS.md
     +-- risultati          grep sulle note, fino a 6 file, con percorso e riga
     |
     v
contesto del modello
```

Esempio di quello che stampa (dati finti, da `examples/`, risposta accorciata):

```
# mee-know — porta d'ingresso
Regole: non inventare; se il fatto non e' qui, dillo; cita il file e la data; dati dei clienti fuori.
Aree: design, prenotazioni, regole
Mappa:
- spazi-e-colori.md · Spazi e colori del pannello — Le due regole di layout che si sbagliano piu spesso.
- senza-disponibilita.md · Widget prenotazioni senza disponibilita — Come si comporta il widget quando non c'e' posto in quella data.
Area: prenotazioni. Consultata: 10/12 18:05.

--- STATO (prime 2 sezioni di MEE_KNOW_STATUS) ---

## 2026-12-10 - Widget prenotazioni: chiuso il caso "tutto pieno"

Fatto: quando la data non ha posto il widget mostra i dati scelti e la prima
data libera, invece di una griglia vuota.

--- RISULTATI (fino a 6 file, con percorso e riga) ---

prenotazioni/senza-disponibilita.md:9: Quando la data scelta non ha posto, il widget non deve mostrare una griglia vuota.
prenotazioni/date-chiuse-a-mano.md:13: - Una data chiusa a mano e' una scelta, non un avanzo: si salta, senza
regole/messaggi-di-errore-corti.md:16: Non si scrive il numero dell'errore interno da solo: se serve, va in fondo,
```

L'area e' quella che nomini nella domanda ("prenotazioni: ..."). Se non ne
nomini nessuna, e' quella con piu' risultati trovati; se non c'e', resta
l'ultima consultata; se non c'e' ancora stato, e' la prima area in ordine
alfabetico, oppure `generale` se le note non sono in sottocartelle.

Quattro cose da sapere:

1. **La porta d'ingresso e' generata, non un file.** Il motore legge il
   frontmatter delle note (`title`, `description`, `aliases`) e stila la mappa.
   Non c'e' niente da tenere aggiornato a mano.
2. **La ricerca e' grep.** Parole, non concetti. Niente LLM, niente vettori,
   niente rete: stesso input, stesso output, e si legge cosa ha trovato.
3. **Il riuso.** `context` salva `{area, mtime, blocco, terms}` in
   `MEE_KNOW_STATE/dove-siamo.json`. Alla domanda dopo riusa il blocco se
   l'area, la data di modifica della cartella e le parole della domanda sono
   abbastanza vicine; se la domanda cambia, ricerica. Quando riusa lo dice su
   stderr. Se tocchi una nota la data cambia e la ricerca si rifa', e lo stesso
   succede se il blocco salvato ha piu' di `MEE_KNOW_MAX_AGE_DAYS` giorni.
4. **Il gate e' opzionale.** Con `mee-know gate` un gancio puo' bloccare le
   modifiche finche' l'agente non ha cercato. Il default non blocca: la porta
   in contesto basta. `context` esegue la ricerca e segna la sessione come
   cercata; esce sempre 0, anche su cartella vuota.

## Installazione

Requisiti: Python 3.10 o superiore per la CLI; nessun pacchetto da installare.
I ganci JS (OpenCode, DSH) girano nel Node dell'agente.

```bash
git clone https://github.com/spectroledge/mee-know.git
cd mee-know
chmod +x bin/mee-know
export PATH="$PWD/bin:$PATH"
```

Poi copia i ganci. Lo script li mette dove ogni agente li cerca e, se trova un
file con lo stesso nome, prima ne fa una copia di sicurezza (`.bak-<data>`):

```bash
bash scripts/install.sh
```

Dove finiscono: `~/.claude/hooks/`, `~/.codex/hooks/`,
`~/.config/opencode/plugin/`, `~/.dsh/plugins/mee-know/`.

Per Claude Code e Codex il file copiato va anche registrato sull'evento di
avvio (`UserPromptSubmit`): quello e' l'unico passo che lo script non puo' fare
al posto tuo. OpenCode e DSH caricano da soli quello che trovano nella loro
cartella dei plugin. I percorsi esatti e i pezzi di configurazione stanno in
`hooks/README.md`.

Se `mee-know` non e' nel `PATH` dell'agente, si indica il percorso con
`MEE_KNOW_BIN`.

Prima di usarlo su note vere, un giro di controllo:

```bash
bash scripts/check.sh
```

## Configurazione

Tutto con variabili d'ambiente. I valori sotto sono i default; la sola
obbligatoria e' `MEE_KNOW_DIR` (o una cartella `memory/` nella cartella del
progetto, che e' il default).

| Variabile | Default | A cosa serve |
| --- | --- | --- |
| `MEE_KNOW_DIR` | `./memory` | La cartella delle note markdown. |
| `MEE_KNOW_STATUS` | `./STATUS.md` | Il file di stato. Se il file non c'e', il blocco STATO si salta. |
| `MEE_KNOW_STATE` | `~/.local/state/mee-know` | Dove finisce `dove-siamo.json` per il riuso, e lo stato del gate. |
| `MEE_KNOW_AREAS` | sottocartelle con note dentro `MEE_KNOW_DIR` | La lista delle aree, separata da virgole. |
| `MEE_KNOW_MAX_AGE_DAYS` | `7` | Un blocco salvato piu' vecchio di N giorni si butta via e la ricerca si rifa'. |
| `MEE_KNOW_BACKEND` | `grep` | Come si cerca. In questa versione c'e' solo `grep`. |
| `MEE_KNOW_BIN` | `mee-know` | Percorso della CLI, usato dai ganci. |

Esempio:

```bash
export MEE_KNOW_DIR="$HOME/progetti/mio-progetto/memory"
export MEE_KNOW_STATUS="$HOME/progetti/mio-progetto/STATUS.md"
mee-know context "come si comporta il widget quando non c'e' posto"
```

## Comandi

| Comando | Cosa fa |
| --- | --- |
| `mee-know context "<domanda>"` | Stampa porta + stato + risultati. Non blocca, esce 0. Con `--json` esce `{decisione, area, blocco, results}`. |
| `mee-know search "<query>"` | Solo la ricerca: fino a 20 righe dai file che contengono le parole, con percorso e riga. |
| `mee-know gate [--session S]` | Esce 2 se in questa sessione non si e' ancora cercato. Opzionale. |
| `mee-know prompt` | Segna la sessione come "da cercare" (lo chiama il gancio a ogni messaggio). |
| `mee-know mark` | Segna la sessione come "cercato". |
| `mee-know status` | Riepilogo: cartella note, numero di note, aree, file di stato, cartella dello stato, gate della sessione, ultimo blocco salvato. |

## Limiti onesti

- **Niente LLM.** mee-know non capisce la domanda: taglia parole e cerca quelle.
  Una domanda con le parole sbagliate non trova la nota giusta. Per questo le
  note hanno `aliases`: se la nota non si trova, quasi sempre e' colpa di un
  alias mancante.
- **Niente vettori in questa versione.** Non c'e' ricerca semantica, non c'e'
  indice da costruire. E' una scelta: grep non sbaglia e non chiama nessuno.
  Quando il magazzino cresce, il passo e' un indice dietro (Agent Memory con
  Qwen in locale, oppure un Postgres gratuito come Supabase) senza toccare le
  note.
- **Niente rete.** Non chiama servizi, non manda telemetria, non manda niente
  da nessuna parte.
- **Il gate e' una cortesia, non una sicurezza.** Un agente che non usa il
  gancio ignora il gate. Serve a ricordare, non a impedire.
- **Non toglie i bug.** Toglie le modifiche fatte al buio e le ricerche
  ripetute. Le prove restano necessarie.
- **La memoria e' di chi la scrive.** Una nota scritta male fa rumore in ogni
  risposta. Meglio poche note corte che un archivio.

## Crediti

Nessuna dipendenza di terze parti nella v0.2: solo la libreria standard di
Python. La lista completa, comprese le cose che la v0.1 usava e la v0.2 non
usa piu', sta in [CREDITS.md](CREDITS.md). L'idea della porta d'ingresso e del
log di stato viene dal Company Brain Starter Kit di Dileep (MIT); il codice e
il motore sono nostri.

## Licenza

MIT per il codice di mee-know. Le parti di altri mantengono la loro licenza.
