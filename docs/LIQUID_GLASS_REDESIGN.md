# Pupitre · refonte « Liquid Glass » (branche `design/liquid-glass`)

Refonte uniquement visuelle et d’interaction de l’espace apprenant et du Laboratoire. Base : `c68691e`
(branche `multimodal/gru-integration`), qui reste intacte et récupérable à tout moment.

## Ce qui change

| Fichier | Rôle |
|---|---|
| `web/ds/glass.css` | Couche centrale chargée après `declic-ds.css` : jetons (matériaux, rayons, ombres, mouvement), matériau de verre partagé, coque flottante, commandes, surfaces, transitions entre pages. |
| `web/ds/glass-lab.css` | Même matériau pour la barre et les boutons du Laboratoire et des pages de recherche (`declic.css`). |
| 20 pages `web/*.html` | Une balise `<link>` ajoutée ; dans `labo.html`, l’encart « Nouveau » passe d’un style en ligne à la classe `lab-new`. |

Rien d’autre n’est modifié : ni le backend, ni les API, ni la base, ni les modèles (MultimodalGRU, EnhancedGRU,
GraphNet), ni les règles pédagogiques, ni le JavaScript des pages, ni les libellés.

## Direction

- **Le verre est réservé à ce qui se manipule ou oriente** : barre de navigation flottante (bureau), barre
  d’onglets flottante (mobile), bouton de profil, menu, dialogues, toasts, rails de filtres, barre de séance,
  sélecteur d’apparence. La sélection active est une « lentille » claire, repérée par le trait orange de DÉCLIC.
- **Le contenu reste opaque** : panneaux, tableaux, graphiques, correction, estimations. Bordure capillaire et ombre
  douce remplacent l’aplat seul ; rayons portés à 14 / 22 / 28 px.
- **Identité conservée** : couleurs de famille (écoute, rythme, jeu, harmonie), orange d’action, Atkinson
  Hyperlegible, pads et motifs, tutoiement, toute la terminologie.
- **Fond** : une lumière de scène fixe (trois halos très légers aux couleurs de DÉCLIC), jamais animée.
- **Mouvement** : appui `scale(.97)` en 110 ms, menus et dialogues qui apparaissent depuis 96 %, transitions entre
  pages (View Transitions) où la lentille de navigation glisse d’un onglet à l’autre. Tout est coupé sous
  `prefers-reduced-motion`.

## Performance et replis

- `backdrop-filter` seulement sur de petites surfaces (barres, menus, dialogues) ; aucun flou plein écran, aucune
  animation continue hors du squelette de chargement (coupé en mouvement réduit).
- Sans `backdrop-filter`, ou avec `prefers-reduced-transparency`, le verre devient une surface opaque.
- Navigateurs sans View Transitions : navigation classique, sans effet.

## Vérifications effectuées

- `pytest` : 760 réussis, 1 ignoré (identique à la base).
- Empreintes SHA-256 de 1 056 fichiers de poids et de données (dont `runtime/learning.sqlite`) : identiques avant / après.
- Instance isolée (port 8795, copie de la base) pilotée par Edge headless : les 10 pages apprenant démarrent sans
  erreur JavaScript ; une séance réelle affiche l’estimation MultimodalGRU avant la réponse (probabilité, modalités
  utilisées / indisponibles, mention expérimentale) ; une réponse soumise produit la correction et le message de suivi.
- Captures bureau 1440 × 900 et mobile 390 × 844, thèmes clair et sombre : `docs/assets/liquid-glass/`.
- Non exécuté : `npm run test:browser` (Playwright n’est pas installé dans ce dossier).

## Lancer

```powershell
git switch design/liquid-glass
.\Launch.ps1 -Restart -Open
```

## Revenir à la version stable

```powershell
git switch multimodal/gru-integration   # c68691e, inchangée
```

Ou, sur cette branche, retirer la couche : supprimer les balises `glass.css` / `glass-lab.css` des pages.
