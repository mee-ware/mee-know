# Sicurezza

mee-know legge file markdown locali e basta. Non apre connessioni, non manda
telemetria, non carica niente da nessuna parte.

## Cosa non deve stare nella memoria

Le note entrano nel contesto del modello, quindi finiscono nei log della
sessione e, molto spesso, nel repository.

- Niente chiavi, token o password, nemmeno scaduti.
- Niente percorsi della macchina di chi lavora (`/Users/...`, `/home/...`).
- Niente nomi, email, indirizzi o numeri di clienti veri: negli esempi solo
  dati finti.
- Niente URL privati o interni.

Se una nota ti serve con un dato vero, scrivi la regola senza il dato: il
dato sta nel sistema, non nella nota.

## Prima di pubblicare un fork o una cartella di memoria

```bash
bash scripts/check.sh
```

Lo script cerca percorsi privati, token e password e lancia le prove. Per un
controllo in piu':

```bash
gitleaks dir . --redact --no-banner
```

Aggiungere a mano la ricerca dei soli percorsi privati:

```bash
rg -n "/Users/|/home/|[\w.+-]+@[\w-]+\.[A-Za-z]{2,}|nvapi-|sk-[A-Za-z0-9]|ghp_|github_pat_" .
```

Che l'albero di lavoro sia pulito non basta: se un commit vecchio contiene un
segreto, il segreto e' ancora nella storia. In quel caso si riparte da un
repository nuovo o si riscrive la storia prima di pubblicare.

## Segnalare un problema

Un problema di sicurezza si segnala in privato ai manutentori, non in una issue
pubblica con dentro un segreto vivo. Se il segreto e' gia' pubblico, prima si
revoca, poi si racconta.
