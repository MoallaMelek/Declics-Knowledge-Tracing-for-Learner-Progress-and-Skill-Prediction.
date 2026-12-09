# Design system V2 « Pupitre »

Remplace `04-DESIGN-SYSTEM.md` (V1), conservé pour l'historique. Planche visuelle : `01-design-system/` dans le zip.

## Fichiers
| Fichier | Rôle |
|---|---|
| `web/ds/theme.js` | thème appliqué avant le premier rendu (script synchrone dans `<head>`) |
| `web/ds/declic-ds.css` | jetons des deux thèmes et composants |
| `web/ds/motifs.js` | emblèmes SVG, temps (`beats`), mot-symbole, familles |
| `web/ds/app.js` | coque, navigation, profil, menu, dialogues, états, choix du thème |
| `web/ds/viz.js` | grille de pratique et niveaux, calculés sur les données réelles |
| `web/ds/pages/*.js` | une page par fichier |

## Thèmes
Préférence « Système » (défaut, suit l'appareil en direct), « Clair » ou « Sombre », mémorisée dans le navigateur (`declic-theme`), synchronisée entre onglets. Bouton dans l'en-tête, choix dans le menu du profil et sur la page Profil. La couleur du navigateur (`theme-color`) suit.

| Jeton | Clair | Sombre |
|---|---|---|
| fond | `#F3F4F6` | `#141518` |
| surfaces 1 / 2 / 3 | `#FFFFFF` / `#E9EBEF` / `#D9DCE3` | `#1D1F24` / `#26282F` / `#353842` |
| texte / secondaire | `#16171B` / `#4A4E58` | `#F1F0EB` / `#B4B7C0` |
| focus | `#3044C4` | `#B3BDFF` |
| juste / faux | `#14663A` / `#A81B40` | `#C5E88C` / `#FF93A8` |
| données Écoute / Rythme | `#4353C9` / `#B26200` | `#98A6FF` / `#FFC15A` |
| données Jeu / Harmonie | `#0B7565` / `#8636AC` | `#62D6C3` / `#D9A2F2` |

Communs : action `#FF7955` (texte `#1A0F0B`), aplats de famille `#98A6FF`, `#FFC15A`, `#62D6C3`, `#D9A2F2` (texte `#16171B`). Juste et faux sont toujours doublés d'une coche ou d'une croix et d'un mot.

## Type, espace, forme
Atkinson Hyperlegible Next (déjà dans le projet, aucun téléchargement), tailles 13 / 15 / 16 / 19 / 23 / 30 / 40 px. Espacements 4, 8, 12, 16, 24, 32, 48, 72. Rayons 6, 10, 14. Largeur de page 1180 px. En vue mobile, les boutons et liens autonomes mesurent au moins 40 px (liens dans une phrase exceptés).

## Mouvement
Courbe `cubic-bezier(.23,1,.32,1)`, 120 / 180 / 320 ms, seulement pour dire un changement d'état : entrée d'écran, appui, touche jouée, frappe, dialogue, message, squelette de chargement. Aucune animation pendant l'audio. `prefers-reduced-motion` les neutralise toutes.

## Composants
En-tête et barre basse ; boutons (primaire corail, secondaire, discret, danger) ; puces de filtre ; temps et jauges avec repère du hasard ; carte « prochaine séance » ; grille de pratique lue comme un séquenceur ; fiche d'exercice ; lecteur d'écoute ; pads de réponse ; portée ; clavier ; surface de frappe ; verdict et comparaison ; bilan ; états (squelette, vide, erreur avec « Réessayer ») ; dialogues et menu.

## Étendre (multimodal à venir)
Une nouvelle activité demande un emblème dans `DRAW`, une compétence dans `SKILL_OF` et une famille ; les composants de séance acceptent un nouveau type de réponse sans changer la coque. Rien de multimodal n'est affiché tant que la fonction n'existe pas.
