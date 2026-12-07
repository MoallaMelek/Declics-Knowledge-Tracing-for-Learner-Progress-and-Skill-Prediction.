# Design system « salle de travail calme »

> Version V1, conservée pour l'historique. La V2 « Pupitre » est décrite dans `07-DESIGN-SYSTEM-V2.md`.

Fichiers : `web/ds/declic-ds.css` (jetons et composants), `web/ds/app.js` (noyau : DOM sans HTML brut, API, profil, menu, dialogues, états), `web/ds/viz.js` (graphiques calculés sur les données réelles), `web/ds/pages/*.js` (une page par fichier).

**Couleurs** : ivoire `#F7F6F0`, forêt `#142D27`, sauge `#A6C5AE`, or `#C99A54`, encre `#202722` ; texte secondaire `#454F48` (≥ 8:1) ; ocre `#7A4E0E` pour « à travailler » ; rouge `#9C2F27` pour les erreurs système seulement ; focus `#0F4A8A`.
**Typographie** : Bodoni Moda (titres, ≥ 1,5 rem), Atkinson Next (texte, 17 px), Atkinson Mono. Échelle 13 / 15 / 17 / 20 / 28 / 32–44 / 36–56.
**Espacement** : 4, 8, 12, 16, 24, 32, 48, 72 px. Rayons 6 et 10. Largeur de page 1120 px.
**Mouvement** : ease-out `cubic-bezier(.23,1,.32,1)`, 120 / 200 / 320 ms ; neutralisé sous `prefers-reduced-motion`.
**Motif signature** : les graduations (ticks) et la jauge de mesure avec repère du hasard, rappel de la mesure musicale.
**Composants** : barre haute / basse, bouton (primaire, secondaire, discret, or, danger), puce de filtre, étiquette, ligne de liste, panneau, hero, jauge, graduations de niveaux, boutons de niveau, graphiques (barres, ligne, tableau), dialogue, menu popover, toast, états (squelette, vide, erreur avec « Réessayer »), clavier musical, portée, zone de frappe, lecteur audio.
