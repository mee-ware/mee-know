# Corpus anonimo di mee-know per il benchmark

Cartella privata, fuori dal repository mee-know. Niente qui dentro e' stato pubblicato, committato o mandato a qualcuno.

## Cos'e'

- `notes/`: 42 note in inglese, in formato mee-know (frontmatter con `title`, `description`, `aliases`, poi corpo in markdown con titolo).
- `questions.tsv`: 142 righe nel formato di `tests/fixtures/prove.tsv`: `domanda<TAB>nota attesa`, piu' una terza colonna ignorata dallo script di misura.
  - 122 domande parafrasate in inglese, almeno una per ogni nota, con parole diverse dal titolo e dalla prima riga della nota.
  - 20 domande trabocchetto su argomenti di cui nessuna nota parla: seconda colonna vuota (attesa = nessun risultato) e `trap` nella terza colonna.
  - Le righe che cominciano con `#` sono commenti, come nel file di esempio del repo.

## Da dove viene

Dalle note vere di lavoro del titolare nella cartella privata `regole-claude/memoria` (circa 350 file), lette in sola lettura. Sono state scelte 42 note che sono regole o procedimenti generali di lavoro (testi e traduzioni, prove e rilasci, WordPress e Playground, qualita' visiva, uso dei modelli, memoria e note). Sono rimaste fuori le note su clienti, prezzi, contratti, credenziali, fatti personali, stato di singoli progetti e versioni di singoli plugin.

## Come si e' ripulito

Ogni nota e' stata riscritta in inglese, fedele al contenuto della nota vera ma generica:

- nessun nome di persona, cliente o azienda, nessun nome di prodotto interno, nessun dominio, link, email, numero di telefono, chiave o token, nessun percorso personale del Mac;
- i nomi dei prodotti interni sono diventati "the plugin", "the widget", "the venue", "the owner";
- i riferimenti a luoghi, locali e persone sono spariti o diventati generici ("a real customer", "the person in charge");
- i numeri di locale e i porti non compaiono; restano solo misure generali (larghezze, tempi, soglie);
- niente e' stato aggiunto che la nota vera non dica; quando la nota vera citava un caso specifico, il caso e' stato tolto e la regola lasciata.

Controllo fatto su tutte le note, su tutte le domande e anche su questo file (senza distinzione fra maiuscole e minuscole): i nomi del titolare e dei suoi prodotti interni, i nomi dei clienti e dei fornitori, i percorsi personali, gli indirizzi web, le chiocciole, le email e i numeri di locale. Esito: zero risultati in tutto il corpus. Restano solo i nomi pubblici delle piattaforme citate dalle regole tecniche (WordPress, WooCommerce, Playwright, Turnstile, SQLite, Docker).

Anche `mee-know lint` sul solo corpus di note non segnala frontmatter mancanti, link rotti o nomi duplicati.

## Come si misura

Con il codice attuale di mee-know, senza toccare il repository (dalla cartella del repo):

```bash
MEE_KNOW_DIR=~/Sviluppo_Locale/mee-know-benchmark-corpus/notes \
  python3 scripts/misura-precisione.py \
  ~/Sviluppo_Locale/mee-know-benchmark-corpus/questions.tsv --backend grep
```

(per la ricerca semantica: `--backend semantic`, se l'endpoint degli embedding e' acceso).

Primo giro di riferimento, solo parole (grep), 2/1/2027: 142 casi, top-1 85, top-6 114, top-40 119.

Nota: `misura-precisione.py` tratta la seconda colonna vuota come attesa mai trovata, quindi i 20 trabocchetti entrano nel totale come mancati. Per il punteggio sui trabocchetti a parte si guarda se una domanda con attesa vuota compare fra i risultati restituiti: la risposta giusta e' nessun risultato.
