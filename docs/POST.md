# La memoria che non paga i token

Ogni mattina leggo le newsletter. Una mi ha portato l'OKF, l'Open Knowledge
Format di Google Cloud: la conoscenza autorevole in file markdown dentro git,
niente embedding, niente similarita'. L'ho provato sul mio caso, ha funzionato,
e da li' e' nata mee-know.

## Il problema: la ruota riscritta

Il magazzino c'era. Le note, le decisioni, i bug gia' risolti, i perché: tutto
scritto. Eppure ogni modello ricominciava da zero. Riscriveva la ruota, spendeva
token, e il modello dopo rifaceva lo stesso errore. Il problema non era il
prompt: era che il magazzino non arrivava mai davanti al modello nel momento in
cui decide.

## L'idea: OKF + RAG

Due memorie, non una:

- **OKF**: le note curate, markdown con frontmatter, dentro git. Per i fatti che
  devono essere esatti: regole, formule, procedure. L'agente legge il file
  approvato, non fa similarita'.
- **RAG**: il resto, sessioni, appunti, codice. Qui la similarita' serve.

Il misto e' l'architettura: OKF per la precisione, RAG per la copertura, un
router che sceglie. Quando il magazzino cresce, la ricerca ibrida (parole
esatte + vettori) e' la parte veloce.

## Come funziona

Prima che il modello risponda, mee-know gli mette davanti tre cose: la porta
d'ingresso (regole, aree, mappa delle note), lo stato del lavoro, e i risultati
della ricerca. Se area, cartella e domanda non cambiano, riusa il blocco: zero
attesa, zero token sprecati. Just in time, non precaricato. Le note stanno in
git: ogni modifica ha una storia.

I ganci sono quattro: Claude Code, Codex, OpenCode, DeepSeek Harness. La
memoria e' una, i modelli sono tanti.

## Il caso mio: un M2 Pro

Sul mio M2 Pro gira tutto: le note, l'embedding Qwen 0.6B (1024 dimensioni,
poco piu' di un giga), MIMO come modello che parla, MTPLX come server locale.
Niente API, niente abbonamento, niente dati che escono: costo zero, privacy
totale. Il modello LLM e' opzionale: la ricerca funziona anche senza.

Su un Mac piu' recente c'e' piu' banda e puoi tenere modelli migliori. Ma il
Qwen piccolo basta per tutti, e l'architettura non cambia. Un modello
multimodale (testo + immagini) puo' leggere anche gli screenshot; il candidato
che sto provando e' Bonsai, ma va misurato prima di dirlo in giro.

## Da dove viene

Non e' roba mia: e' roba letta e provata.

- **OKF**, Google Cloud, giugno 2026: la conoscenza in markdown, separata dal
  RAG.
- **Company Brain Starter Kit** di Dileep (MIT): la porta d'ingresso, il log di
  stato, "fonte e data", "riscrivi, non accodare". Idee, non codice.
- **Agent Memory** (Apache-2.0) e **Qwen3-Embedding-0.6B** (Apache-2.0): il
  pezzo semantico, quando serve.
- **MTPLX**: il server locale su Apple Silicon.

## Il metodo

Leggere, provare, misurare, scrivere. Ogni cosa che entra nel magazzino e'
passata da un test con domande vere: 48 frasi, una quota tenuta da parte. Il
trap test: tre risposte citate, due "non lo so". Se il modello inventa, la
memoria non e' pronta.

La tecnologia cambia in fretta; il metodo no.

## Il repo

mee-know e' su `github.com/spectroledge/mee-know`. La guida completa, con
l'installazione passo passo, il caso M2 Pro, i modelli locali e i costi zero, e'
in `docs/GUIDA.md`. Il magazzino e' tuo, il motore e' sostituibile.
