---
title: Spazi e colori del pannello
description: Le due regole di layout che si sbagliano piu spesso.
aliases: [layout, box, contrasto]
---

# Spazi e colori del pannello

- Un box largo con `width: 100%` e `max-width` si centra con `margin: 0 auto`
  e `box-sizing: border-box` sull'elemento stesso. Se il bordo sinistro non
  torna, si guarda prima il `box-sizing` e solo dopo i margini.
- Il testo si legge solo con contrasto sufficiente: nessun grigio chiaro su
  fondo bianco, nessun testo sopra un'immagine senza velo.

Il motivo: gli errori di spaziatura si notano a occhio, quelli di contrasto
si scoprono quando il locale lavora al telefono, al sole.
