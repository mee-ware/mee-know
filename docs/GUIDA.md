# mee-know — la guida completa

Questa guida spiega come funziona mee-know, perché è nato, come si installa, e
come si aggiunge il pezzo semantico (Qwen + MTPLX) se il magazzino cresce. La
v0.2 del repo e' volutamente povera: grep, zero dipendenze. Tutto il resto e'
opzionale e si accende solo se serve.

## 1. Perche' esiste

Il magazzino c'era. Le note, le decisioni, i bug gia' risolti, i perché: tutto
scritto. Eppure ogni modello ricominciava da zero: riscriveva la ruota, spendeva
token, e il modello dopo rifaceva lo stesso errore.

Il problema non e' il prompt. E' che il magazzino non arriva mai davanti al
modello nel momento in cui decide. mee-know e' nato per metterlo li': una porta
d'ingresso, lo stato del lavoro, i pezzi che c'entrano con la domanda, prima
che il modello risponda. Una volta, uguale per tutti i modelli.

Il metodo viene da due idee recenti:

- **OKF, Open Knowledge Format** (Google Cloud, giugno 2026): la conoscenza
  autorevole sta in file markdown con frontmatter, dentro git. Niente embedding,
  niente similarita', niente indice da ricostruire: l'agente legge il file
  approvato e prende la risposta esatta.
- **RAG** per tutto il resto: messaggi, sessioni, appunti non curati. Qui la
  similarita' serve, ma non basta da sola.

L'architettura giusta e' il misto: OKF per i fatti che devono essere esatti,
RAG per il resto, e un router che sceglie. Quando il magazzino cresce, la
ricerca ibrida (parole esatte + vettori, per esempio BM25 + pgvector su
Supabase) e' la parte veloce.

## 2. Le tre parti

1. **Le note (OKF).** File markdown in una cartella, con frontmatter
   `title` / `description` / `aliases`. Una nota per concetto. Le note vecchie
   non si cancellano: si riscrivono o si segnano come superate.
2. **Lo stato.** Un file `STATUS.md` con le sezioni piu' recenti in cima: cosa
   e' stato fatto, cosa resta, cosa e' aperto. E' il log di sessione che il
   modello legge per primo.
3. **La ricerca.** `mee-know context "<domanda>"` costruisce il blocco:
   porta d'ingresso (regole, aree, mappa delle note), prime due sezioni di
   `STATUS.md`, risultati grep. Se area, cartella e domanda non cambiano, riusa
   il blocco: zero attesa, zero token sprecati.

Tutto sta in **git**: ogni modifica ha una storia, un autore, una data. Niente
Notion, niente account, niente SaaS.

## 3. La v0.2: grep, zero dipendenze

La CLI e' Python 3.10+, sola libreria standard. Non chiama nessun modello, non
manda niente in rete. La ricerca e' grep: parole, non concetti. E' la scelta
giusta per iniziare: nessun indice da costruire, nessun servizio da avviare,
risultati leggibili (file e riga).

Limite dichiarato: una domanda con le parole sbagliate non trova la nota. Per
questo il frontmatter ha `aliases`.

## 4. La versione completa (opzionale)

Quando il magazzino cresce (migliaia di note, sessioni, codice), si aggiunge un
indice dietro, senza toccare le note:

- **Agent Memory** (Apache-2.0): servizio locale di memoria con ricerca
  semantica, su `localhost:3111`.
- **Qwen3-Embedding-0.6B** (Apache-2.0): l'embedding, 1024 dimensioni, servito
  in locale da un endpoint OpenAI-compatibile (nel nostro caso MTPLX/MLX su
  `:8000`). Pesa poco piu' di un giga: su un M2 Pro sta comodo.
- **MTPLX**: il server locale dei modelli su Apple Silicon (chat e, nel nostro
  setup, l'embedding). Opzionale: il modello LLM non serve per la ricerca.
- **Supabase/Postgres** (piano gratuito, 500 MB): l'alternativa all'indice
  locale, con pgvector e ricerca ibrida BM25 + vettori.

La regola: le note restano markdown, l'indice e' sostituibile, il modello LLM e'
opzionale. Il cervello e' il magazzino, non il motore che lo cerca.

## 5. Installazione (v0.2)

```bash
git clone https://github.com/spectroledge/mee-know.git
cd mee-know
export PATH="$PWD/bin:$PATH"
export MEE_KNOW_DIR="$PWD/examples/memory"
export MEE_KNOW_STATUS="$PWD/examples/STATUS.md"
mee-know context "booking senza disponibilita"
```

Poi, nella tua cartella vera:

```bash
export MEE_KNOW_DIR="$HOME/il-mio-magazzino"
export MEE_KNOW_STATUS="$HOME/il-mio-magazzino/STATUS.md"
mee-know context "come si pubblica su Cloudflare?"
```

I ganci per i quattro agenti:

```bash
bash scripts/install.sh
```

Lo script copia i ganci in `~/.claude/hooks/`, `~/.codex/hooks/`,
`~/.config/opencode/plugin/` e `~/.dsh/plugins/mee-know/`, con backup. Se
preferisci, usa `MEE_KNOW_BIN` o metti `bin/` nel PATH.

Le prove:

```bash
bash scripts/check.sh
```

## 6. Il caso mio: M2 Pro

Sul mio M2 Pro gira tutto: le note, Agent Memory, l'embedding Qwen 0.6B, i
ganci, l'agente. Il modello di embedding e' piccolo (circa 1,2 GB in fp16) e
lascia respiro al resto. Non serve una macchina nuova per iniziare.

Su un Mac piu' recente (M5 Pro e simili) c'e' piu' banda e piu' memoria: puoi
tenere un embedding piu' grande, o un LLM locale piu' veloce. Ma il Qwen 0.6B
va bene per tutti: e' la base, occupa poco, e l'architettura non cambia. Il
modello LLM e' opzionale: la ricerca funziona anche senza.

### Il modello locale (opzionale)

La ricerca non ha bisogno di un LLM. Se vuoi che sia un modello locale a leggere
il blocco e rispondere, va benissimo: nel nostro caso e' MIMO servito da MTPLX,
tutto sul Mac. Un modello piccolo e multimodale (testo + immagini) puo' leggere
anche gli screenshot delle note; il candidato che stiamo provando e' Bonsai, ma
va misurato prima di dirlo in giro.

Vantaggi: niente API, niente abbonamento, niente dati che escono. Il costo e'
solo l'hardware che hai gia'. Lo svantaggio: un modello piccolo sbaglia piu' di
uno grande; per questo la memoria resta la parte importante, e il modello si
cambia quando serve.

## 7. Scaricare i modelli con MTPLX

MTPLX e' il nostro server locale su Apple Silicon. I comandi:

```bash
mtplx setup      # prepara la cache dei modelli
mtplx start      # setup interattivo: scegli il modello e la modalita'
mtplx serve --model <id>   # server OpenAI/Anthropic-compatibile
mtplx ask "ciao"           # una prova veloce
```

I modelli stanno in `~/.mtplx/models`. L'embedding Qwen si serve su un endpoint
OpenAI-compatibile (`/v1/embeddings`); nel nostro setup risponde su
`:8000` con il nome `text-embedding-qwen3-embedding-0.6b`, 1024 dimensioni.
Se non hai MTPLX, va bene qualunque endpoint compatibile: Ollama, LM Studio,
o un servizio cloud.

## 8. Misurare, non indovinare

Prima di cambiare qualsiasi cosa, un test con domande vere: 50 frasi prese dai
messaggi e dai commit, e una quota tenuta da parte. Le misure salvate nella
nostra storia: con il solo vettoriale 35 su 48 file giusti in lista, 30 nei
primi cinque; con la ricerca per parole esatte 4 su 17. L'ibrido e' il passo
dopo, e va misurato sulla catena intera, non sul pezzo.

Il trap test: tre domande con risposta citata, due a cui il modello deve dire
"non lo so". Se inventa, la memoria non e' pronta.

## 9. Crediti

- **OKF, Open Knowledge Format** — Google Cloud, giugno 2026: l'idea della
  conoscenza autorevole in markdown dentro git, separata dal RAG.
- **Company Brain Starter Kit** di Dileep (MIT): la porta d'ingresso, il log di
  stato, la regola "fonte e data", "riscrivi, non accodare". Idee, non codice.
- **Agent Memory** (Apache-2.0): il backend semantico della versione completa.
- **Qwen3-Embedding-0.6B** (Apache-2.0): l'embedding.
- **MTPLX**: il server locale dei modelli su Apple Silicon.

## 10. Il metodo

Ogni mattina leggo le newsletter, mi fermo su quello che mi interessa, lo provo
su un caso vero e lo misuro. Se funziona, entra nel magazzino; se non funziona,
resta fuori. E' cosi' che siamo arrivati a OKF, al Qwen piccolo, al misto
semantica + parole esatte. La tecnologia cambia in fretta; il metodo no:
leggere, provare, misurare, scrivere.

Se ti interessa, il repo e' qui: `github.com/spectroledge/mee-know`.
