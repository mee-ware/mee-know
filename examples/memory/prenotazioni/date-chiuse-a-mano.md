---
title: Una data chiusa a mano resta chiusa
description: Un controllo automatico non deve riaprire una scelta fatta dal locale.
aliases: [giorno chiuso, eccezione, capienza zero]
---

# Una data chiusa a mano resta chiusa

Se una data ha capienza zero perche' il locale l'ha chiusa a mano, nessuno
script deve considerarla un errore e riaprirla.

- Si controlla solo cio' che e' ancora in vendita.
- Una data chiusa a mano e' una scelta, non un avanzo: si salta, senza
  segnalarla come guasto.
- Una data in vendita che punta a una regola che non segue piu' e' invece un
  avanzo vero, e si segnala.

Il motivo: un controllo che grida su una scelta legittima insegna a ignorare
i controlli, e il giorno dopo si ignorano anche quelli veri.
