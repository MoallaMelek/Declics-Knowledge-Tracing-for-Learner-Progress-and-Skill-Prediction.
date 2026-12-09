# Direction artistique V2 « Pupitre » (Interactive Music Intelligence)

La V2 garde l'architecture, la navigation, le profil, les routes et la présentation des prédictions de la V1. Elle remplace le langage visuel : DÉCLIC doit ressembler à un instrument de travail musical, pas à un tableau de bord générique ni à une « appli IA ».

## Trois pistes explorées
Rendues sur le même contenu (accueil et question d'intervalle, 1440 et 390 px). Planche : `00-direction/variantes.png` dans le zip.

| Piste | Idée | Décision |
|---|---|---|
| **A « Pupitre »** | Pads et temps groupés par quatre, aplats de couleur par famille avec un dessin musical, corail pour l'action | **Retenue** : dense et lisible, le même langage sur toutes les pages, fonctionne en clair et en sombre, tient sur 390 px |
| B « Affiche » | Grand aplat bleu, titre géant, arcs concentriques | Écartée : sur 390 px les arcs recouvraient le bouton principal, l'affiche repoussait les données hors du premier écran, la séance en deux moitiés éloignait les réponses de l'écoute |
| C « Résonance » | Orbe central à anneaux, réponses en pilules | Écartée : proche d'une appli de méditation ou « IA » (halos, dégradés), très peu d'information, et des anneaux animés pendant l'écoute auraient pu gêner la mesure |

## Vocabulaire musical
- **Les temps** : des segments groupés par quatre disent l'avancement d'une séance, les niveaux, les réussites.
- **Les familles** : Écoute (bleu lavande), Rythme (ambre), Clavier et lecture (turquoise), Harmonie (mauve). Un aplat et un emblème SVG fixe par activité.
- **Le mot-symbole** : l'accent du É est un trait corail net, le « déclic ».
- **Les objets de l'instrument** : portée sur une feuille claire dans les deux thèmes, clavier au centre, surface de frappe éteinte pendant l'écoute puis allumée quand c'est au tour de l'apprenant.

## Contre les automatismes visuels
Aplats sans dégradés décoratifs ni verre dépoli, pas de grille de trois cartes identiques, un seul accent d'action, aucune donnée ni fonctionnalité inventée, une seule police très lisible.

## Validité des mesures (règles testées)
- Aucun emblème sur les écrans de question, de correction et de mesure : un dessin ne doit jamais orienter une réponse. Les emblèmes sont identiques d'un essai à l'autre et ne représentent aucun stimulus.
- La barre de séance montre seulement « fait » et « en cours », jamais juste ou faux.
- Rien ne bouge pendant la lecture d'un stimulus ; l'état « en écoute » est un changement fixe.
- Stimuli, règles de correction, limites de réécoute, seuils, minutages et événements enregistrés sont ceux de la V1. Aucun fichier de `axis7/` n'est modifié ; dans `web/learn/`, seuls trois textes de `widgets.js` passent au tutoiement.
- La prédiction O08 reste présentée comme une formule de référence, jamais comme un réseau de neurones.
