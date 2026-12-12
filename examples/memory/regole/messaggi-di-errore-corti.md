---
title: Messaggi di errore corti e con la via d'uscita
description: Come si scrive un errore che l'utente riesce a usare.
aliases: [errore, messaggio, help]
---

# Messaggi di errore corti e con la via d'uscita

Un messaggio di errore dice tre cose, in una o due righe: cosa e' andato
storto, con quale dato, e cosa fare adesso.

- Prima riga: il fatto, senza "oops" e senza punti esclamativi.
- Poi il dato che ha causato l'errore (campo, valore, riga).
- Poi una via d'uscita vera: un comando da lanciare o un campo da correggere.

Non si scrive il numero dell'errore interno da solo: se serve, va in fondo,
fra parentesi, per chi legge i log.
