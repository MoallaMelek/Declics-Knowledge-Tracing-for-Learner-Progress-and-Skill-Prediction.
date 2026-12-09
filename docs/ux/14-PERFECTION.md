# Passe de perfectionnement (branche `design/product-perfection`, base `e1141e1`)

## Données incohérentes : causes et corrections

| Constat | Cause | Correction |
|---|---|---|
| 8 jours pratiqués au tableau de bord, 7 au profil, 374 réponses des deux côtés | Le profil lisait `progress.days`, groupé par date **UTC** ; les autres pages groupent par date locale. 16 réponses données après 23 h UTC le 15 novembre tombent le 16 à Tunis. | Le profil compte avec la même fonction que les autres pages (`viz.practiceDays`). |
| « il y a N jours » et « hier » | Tranches de 24 h au lieu de jours de calendrier | Calendrier local partout |
| « franchi » et « acquis » | Deux notions affichées sans distinction | `viz.levelCounts` : franchi = critère atteint au moins une fois ; acquis = tenu aujourd'hui ou couvert par un niveau plus difficile |
| Ancien bilan annonçant un niveau franchi plus tard | `newly_mastered` comparait avec tout l'historique | Corrigé au serveur (`learning.newly_mastered`) : seules les réponses jusqu'à la fin de la séance comptent. Aucune donnée ni règle de maîtrise modifiée. |
| Proposition de suite sur un ancien bilan | Calculée à la lecture | Présentée comme « À faire aujourd'hui », hors du bilan |
| Correction « Reproduire un rythme » (introduite à la phase précédente) | La tolérance, en battements, était comparée à des secondes : schéma masqué à tort ou zone de tolérance trop large | Conversion à 90 bpm. La notation du serveur n'a jamais été touchée. |

## Compréhension

- Tableau de bord : « Ton avancée dans le parcours » (étapes) est séparé de « Ce qui change, à niveau égal » (premières réponses contre les plus récentes, deux paquets disjoints de 8 à 12 ; pas de comparaison sous 16 réponses ; pas de conclusion sous 3 réponses d'écart sur 10).
- Progression : la même comparaison pour tous les niveaux (les écarts nets d'abord, quatre visibles, les autres dépliables), avec ceux qui manquent de réponses.
- Compétences : critères de classement écrits, petits échantillons signalés, compétence proposée repérée.
- Cadences : la phrase accord par accord, relue dans les notes jouées et vérifiée contre la bonne réponse.
- Rythme avec un autre nombre de frappes : deux lignes en temps réel, aucune association inventée.

## Évaluation initiale et mesure de seuil

Le schéma de la tâche et la zone de frappe agrandie y sont retirés ; la disposition grand écran ne s'y applique pas. **Différence restante** : le bouton d'écoute a la forme introduite à la phase précédente, et l'habillage Pupitre diffère de l'interface d'origine. Questions, stimuli, consignes, réécoutes, seuils, notation, ordre et enregistrement des prédictions sont inchangés. La neutralité psychométrique n'est pas démontrée : aucun test avec des participants.

## Principes repris des skills de design (lus, aucun code exécuté)

| Source | Principe | Modification |
|---|---|---|
| Emil Kowalski, `emil-design-eng` | Ne pas animer ce qu'on voit des dizaines de fois | Plus d'entrée animée à chaque question |
| Impeccable, `craft-floor` | Pas de liseré coloré sur le côté d'un élément de liste | Historique : contour complet |
| Impeccable, `craft-floor` | États, contrastes, composition à chaque largeur | Contrôle à 6 largeurs, débordement à 1024 px corrigé |
| `redesign-existing-projects` | Paragraphes sans mot isolé ; améliorer sans reconstruire | `text-wrap: pretty` ; retouches ciblées |

Déjà conformes et inchangés : courbe d'accélération, survol réservé à la souris, mouvement réduit, sélection et curseur aux couleurs, thème appliqué avant l'affichage.

## Vérifications

682 tests réussis et 1 ignoré ; 10 parcours sur 10 (le script attendait « Bonjour » et échouait le soir, il accepte maintenant « Bonsoir ») ; évaluation de 30 questions jouée 4 fois ; 12 exercices en clair et sombre (390 et 1440 px) ; 7 pages à 320, 390, 768, 1024, 1440 et 1920 px dans les deux thèmes ; contrôles automatiques d'accessibilité (reste le lien « laboratoire » inséré dans une phrase).

## Limites

- Chromium seulement ; ni Firefox, ni Safari, ni lecteur d'écran, ni appareil tactile physique. Aucun son écouté (voir la liste d'écoute dans `13-DEMONSTRATION.md`). Latence tactile non mesurée.
- Aucune mesure de performance chiffrée. La page profil fait une requête de plus ; le bilan une de moins.
- Aucun test utilisateur : la meilleure compréhension n'est pas démontrée.
- Les ajouts allongent les pages : sur téléphone, le tableau de bord passe d'environ 3070 à 3980 px.
- Le laboratoire `parcours.html` groupe encore les jours en UTC.
- Les profils ne sont pas protégés (`11-SECURITE-PROFILS.md`).
- Aucun nouveau modèle branché (`12-TRANSMISSION-WORK.md`).
