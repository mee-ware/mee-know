# Come si scrive una nota

Una nota e' markdown con un frontmatter corto:

```markdown
---
title: Nome corto
description: Una riga che dice quando questa nota serve.
aliases: [parola, altra parola]
---

# La regola

Cosa deve fare l'agente, e perche'.
```

Regole:

- Una decisione per file. Un file che dice tre cose sono tre note.
- Prima la regola, poi il motivo: il motivo e' cio' che permette di applicarla
  a un caso nuovo.
- `description` sta su una riga: e' quella che compare nella mappa della porta
  d'ingresso.
- `aliases`: le parole con cui l'utente o l'agente chiamerebbero la cosa, cosi'
  la ricerca grep la trova.
- Le note restano corte: oltre 40 righe e' un documento, non una nota.
- Solo dati finti. Mai nomi, email, chiavi o indirizzi veri (vedi
  `../memory/regole/niente-dati-veri.md`).
