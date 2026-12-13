# Crediti

La v0.2 non usa librerie di terze parti: solo la libreria standard di Python
3.10 o superiore. Quello che segue e' il resto, diviso fra cio' che serve e
cio' che non serve piu'.

## Quello che serve

### Agent Memory (rohitg00/agentmemory)

- **Progetto:** https://github.com/rohitg00/agentmemory (Apache-2.0)
- **Usato per:** l'indice e la ricerca della base: `~/bin/kb` interroga
  `http://localhost:3111/agentmemory/smart-search`, e `~/bin/kb-context` legge
  `~/.agentmemory/caricati-memorie.json`. mee-know chiama questa CLI, non
  importa il loro codice, ma senza Agent Memory la ricerca non risponde.
  Grazie: e' il motore che tiene il magazzino grande cercabile in locale.

### Python

- **Progetto:** Python
- **Licenza:** PSF License
- **Usato per:** la CLI `bin/mee-know` e i ganci in `hooks/claude-code/` e
  `hooks/codex/`. Nessun pacchetto oltre alla libreria standard.

### Gli agenti che ospitano i ganci

mee-know non contiene il loro codice: scrive un gancio con l'API pubblica che
ognuno di loro mette a disposizione.

- **Claude Code:** gancio `UserPromptSubmit`. Il gancio e' in
  `hooks/claude-code/`.
- **Codex:** lo stesso gancio, con i percorsi di Codex, in `hooks/codex/`.
- **OpenCode** (https://github.com/anomalyco/opencode): plugin con
  `chat.message`, in `hooks/opencode/`. Licenza di OpenCode: vedi il loro
  repository.
- **DeepSeek Harness (DSH):** plugin con l'evento `llm/stream`, in
  `hooks/dsh/`.

## Ispirazione (idee, non codice)

- **OKF, Open Knowledge Format** di Google Cloud (giugno 2026): la conoscenza
  autorevole in markdown dentro git, separata dal RAG. E' l'idea al centro
  dell'architettura; nessuna specifica o codice e' stato copiato.
- **Company Brain Starter Kit** di Dileep (kvsdileep), licenza MIT:
  https://github.com/kvsdileep/company-brain-starter-kit
  Ispirazione per la porta d'ingresso, il log di stato, la regola "fonte e
  data" e "riscrivi, non accodare". Nessun file e' stato copiato: mee-know ha
  un motore diverso (grep locale, iniezione prima della risposta, riuso per
  area).

## Quello che non serve piu'

La v0.1 indicizzava le note in un servizio esterno e cercava per similarita'.
La v0.2 usa `grep` e non chiama niente. Quindi, in questa versione, mee-know
**non usa**:

- **Agent Memory** non e' piu' un backend interno: resta pero' il servizio che
  la CLI `~/bin/kb` interroga, quindi il credito e' nella sezione "Quello che
  serve" qui sopra, non qui.
- **Qwen3-Embedding-0.6B** (Qwen, Apache-2.0,
  https://huggingface.co/Qwen/Qwen3-Embedding-0.6B): modello di embedding
  suggerito dalla v0.1. La v0.2 non usa embedding.

Se mescoli le due versioni, la regola resta: i crediti si mettono solo per il
codice che c'e' davvero.

## Licenza

MIT per il codice di mee-know. I progetti qui sopra mantengono la propria
licenza e la propria paternita'.
