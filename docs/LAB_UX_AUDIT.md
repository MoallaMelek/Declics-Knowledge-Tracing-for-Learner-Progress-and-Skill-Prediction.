# Laboratoire DÉCLIC · audit UX et refonte de la lecture des résultats

Périmètre : `web/labo.html` (Laboratoire) et `web/temporal.html` (Temporal Intelligence Lab), plus une couche partagée `web/lab/explain.js` et `web/lab/explain.css`. Les autres pages du Laboratoire (Rejeu O08, Élèves virtuels, archives) ne sont pas modifiées.

Aucune métrique, aucun artefact et aucun calcul serveur n'ont été modifiés. Les seuls nombres nouveaux à l'écran sont des différences, des rapports et des moyennes calculés dans le navigateur à partir des valeurs déjà publiées (`artifacts/phase7/summary.json`, `web/temporal/results.json`, `/api/v5/musical/models`). Chaque règle de verdict est affichée sur la page.

![Laboratoire après refonte](assets/lab-ux/labo-apres.jpg)

## 1. Audit de l'existant (avant modification)

### Laboratoire (`labo.html`)

| Constat | Gravité |
|---|---|
| La page s'ouvre sur l'état technique du serveur (`/api/readiness`, révision git, générations) : ce qu'un jury lit en premier n'est pas une conclusion. | Forte |
| Bancs Phase 7 : deux barres partant de zéro pour 0,5179 et 0,5242. Les barres paraissent identiques, alors que la question est précisément l'écart. | Forte |
| Seule la moyenne est montrée. Impossible de voir que le réseau gagne sur les 3 découpages SingPAD mais seulement 1 sur 3 pour Yousician et AMME. | Forte |
| Aucun écart chiffré (absolu ou relatif), aucune définition de log-loss ou MAE, « plus bas = meilleur » une seule fois dans un sous-titre. | Forte |
| Verdict textuel minimal : « Le réseau obtient la valeur moyenne la plus basse », sans dire si c'est beaucoup. | Moyenne |
| « Modèles servis » : `perte logarithmique 0,5175` sans repère, alors que le registre publie AUC, Brier et un diagramme de calibration non affichés. | Moyenne |
| Résultats riches de Phase 7 jamais montrés : variantes d'architecture, tous les contrôles candidats, recalibrage, test de robustesse. | Moyenne |
| Texte serveur brut à l'écran : « Promotion … : none; Phase 6 active models preserved ». | Faible |

### Temporal Intelligence Lab (`temporal.html`)

| Constat | Gravité |
|---|---|
| Le verdict « L'effet varie selon le découpage » est techniquement juste mais ne répond pas à la question « est-ce utile ? ». | Forte |
| Aucun schéma : le lecteur ne sait pas ce que le modèle reçoit (pause avant reprise, intervalles passés, inactivité). | Forte |
| Écarts affichés à 4 décimales : `−0,0000`, `[0,0000 ; 0,0074]`. Une borne positive (0,000016) s'affiche comme zéro alors qu'elle rend l'écart significatif. | Forte |
| Intervalles de confiance uniquement en texte dans des tableaux : on ne voit pas qu'ils traversent tous zéro. | Forte |
| Aucun repère de taille : impossible de voir que l'effet du temps est ~25 fois plus petit que l'écart avec un GRU standard. | Forte |
| « Pause médiane 0,05 h » (3 minutes) : unité illisible. | Moyenne |
| Le curseur de scénario montre une prévision qui *monte* avec la pause, sans signaler que ce sens est contre-intuitif ni pourquoi. | Moyenne |
| Les données brutes (réussite stable ~73–77 % quelle que soit la pause) ne sont pas reliées au verdict, alors qu'elles l'expliquent. | Moyenne |
| Titre et sous-titre qui se chevauchent dans le bandeau ; graphiques en canvas sans infobulle ni accès clavier. | Faible |

### Ce qui devait être vu d'abord / ensuite / en détail

- **Niveau 1** : verdict par base, effet du temps, ce qu'il faut retenir, ce que cela ne prouve pas, décision.
- **Niveau 2** : comparaison par découpage, taille de l'effet, effet selon la pause, données brutes, sensibilité du modèle.
- **Niveau 3** : toutes les tables, contrôles candidats, variantes, recalibrage, robustesse, intervalles exacts.

## 2. Améliorations apportées

### Couche partagée (`web/lab/explain.js`, `explain.css`)

- Glossaire des métriques (log-loss, MAE, Brier, AUC, ECE, Δ apparié, IC 95 %, graine) : ce que ça mesure, sens de lecture, repère, pourquoi ça compte. Chaque nom de métrique à l'écran renvoie à sa définition.
- Statuts visuels toujours accompagnés d'un libellé : gain robuste, gain robuste mais minime, avantage modeste, égalité pratique, indiscernable de zéro, dégradation.
- Graphes SVG redessinés à la largeur réelle (texte lisible sur mobile), avec infobulle au survol et au clavier : intervalles autour de zéro, haltères réseau/contrôle, barres, lignes, diagramme de fiabilité.
- Formatage : pas de `−0,0000`, cinq décimales quand une valeur est proche de zéro, signe explicite, durées en minutes / heures / jours.

### Laboratoire

- Nouvel ordre : **En bref** → **Lire les chiffres** → Réseau contre contrôle → Modèles servis → Trajet d'une prévision → État du système → Limites → Outils → Archives.
- **En bref** : une carte par base avec statut, écart en langage courant (« le réseau obtient une log-loss 1,2 % plus basse », « se trompe de 1,38 point de score sur 100 de plus »), nombre de découpages gagnés et lecture. Une quatrième carte résume l'effet du temps. Trois encadrés : À retenir, Implication pour DÉCLIC, Ce que cela ne prouve pas. Les règles de verdict sont dépliables.
- **Réseau contre contrôle** : haltères par graine + moyenne (axe resserré et signalé), écart relatif en grand, lecture automatique, avertissement quand la variation entre découpages dépasse l'écart moyen ou quand l'échantillon est petit.
- **Niveau 3** : « Qu'est-ce qui rend le réseau meilleur sur SingPAD ? » (variantes d'architecture contre le contrôle), tables par découpage avec Δ, tous les contrôles candidats, recalibrage par température, robustesse à un historique incomplet.
- **Modèles servis** : AUC, Brier et log-loss traduits (« le modèle place la note réussie plus haut 70 % du temps », réduction d'environ 10 % du Brier par rapport à un prédicteur constant sur les mêmes notes), diagramme de fiabilité dépliable avec lecture calculée.

### Temporal Intelligence Lab

- Titre-question : « Qu'apporte le temps entre les séances ? » et verdict immédiat : **Gain non démontré**.
- **Réponse courte** : quatre encadrés (Est-ce utile ? Où ça pourrait aider ? Où ça n'aide pas ? Verdict et décision) et un graphe des trois Δ avec leur IC 95 % autour de zéro.
- **Comment le modèle voit le temps** : schéma de la ligne du temps distinguant ① historique classique, ② intervalles passés, ③ pause avant la reprise, ④ inactivité longue (> 30 j), puis comparaison GRU standard / EnhancedGRU / Time-Aware.
- **Quelle taille fait cet effet ?** : toutes les modifications sur la même échelle. L'effet du temps (~0,0003) contre DKT (~0,0076, ×25) et le contrôle classique (~0,022, ×73).
- **Selon la durée de la pause** : 15 intervalles (5 classes × 3 graines) ; 4 points sur 6 penchent vers le temporel après 7 jours, aucun intervalle n'exclut zéro, 35 à 56 élèves par classe.
- **Données brutes** reliées au verdict : la réussite reste entre 73 et 77 % quelle que soit la pause, donc peu de signal à apprendre.
- **Reprise simulée** : lecture du sens contre-intuitif (prévision qui monte avec la pause), zone hors entraînement visible, écart avec l'original affiché.
- **Toutes les métriques** : meilleure valeur par colonne en gras, colonne Δ relatif, statut par ligne d'ablation, tables dépliables.
- **Conclusions** : verdict, décision recommandée, implication pour DÉCLIC, ce que cela ne prouve pas.

## 3. Choix UX et raisons

1. **La conclusion avant le chiffre.** Un jury lit les deux premiers écrans. Les verdicts y sont, les détails restent accessibles en dépliant.
2. **Un écart se montre comme un écart.** Pour des valeurs proches (0,518 contre 0,524), une barre depuis zéro cache la différence. Les haltères et les intervalles autour de zéro rendent la différence et son incertitude visibles. Quand un axe ne part pas de zéro, la légende le dit.
3. **Des règles écrites plutôt que des adjectifs.** « Modeste », « égalité pratique » et « indiscernable de zéro » suivent des seuils affichés. Pour Phase 7, qui ne publie pas d'IC par base, la page dit explicitement que « cohérent sur 3 découpages » n'est pas un test statistique.
4. **Un repère pour chaque métrique.** Brier comparé au prédicteur constant, AUC à 0,5, l'effet du temps à l'écart DKT et à l'écart du contrôle classique.
5. **Le texte suit les données.** Les phrases d'interprétation (nombre de découpages gagnés, part des notes dans l'heure, bornes des écarts) sont calculées à l'exécution ; si les artefacts changent, le texte change.
6. **Identité visuelle conservée.** Mêmes jetons (papier, encre, bleu d'édition), mêmes polices, mêmes composants. Deux couleurs de série seulement, validées pour le daltonisme (bleu #2E6FA6 / or #B08414), et les statuts portent toujours un libellé.
7. **Accessibilité.** Infobulles au clavier, `aria-label` sur chaque marque, tables conservées comme vue textuelle de chaque graphe, aucun débordement horizontal à 390, 768 et 1280 px.

## 4. Sections les plus transformées

1. Temporal Intelligence Lab dans son ensemble, en particulier la réponse courte, le schéma, la taille de l'effet et l'analyse selon la pause.
2. Le haut du Laboratoire : En bref et Lire les chiffres sont nouveaux.
3. Les bancs Phase 7 : barres remplacées par une comparaison découpage par découpage, avec niveau 3 complet.

## 5. Ce qui reste difficile à interpréter

- **La log-loss elle-même** n'a pas d'unité intuitive. La page la présente toujours en écart relatif et en comparaison ; aucune traduction en « pourcentage de bonnes réponses » n'est proposée, parce qu'elle serait fausse.
- **Les bancs Phase 7 n'ont pas d'intervalle de confiance par base.** Le verdict SingPAD (« avantage modeste ») repose sur 3 découpages qui se recouvrent. Il faudrait publier un bootstrap apparié réseau contre contrôle pour le qualifier de robuste.
- **Le repère Brier 0,1889** vient de la graine 42 de Phase 7 ; il n'est affiché pour le modèle servi que lorsque le nombre de cibles est identique (62 152).
- **Yousician et AMME** : la MAE se traduit en points de score, mais le score lui-même (score agrégé du jour, similarité mélodique) reste une cible abstraite.
- **Le scénario synthétique** montre une sensibilité du modèle, pas un effet sur un élève ; malgré les encadrés, un lecteur pressé peut y voir un effet causal.

## 6. Mini audit final

| Avant | Maintenant | Reste perfectible |
|---|---|---|
| La page s'ouvre sur l'état du serveur | Elle s'ouvre sur les verdicts et la décision | Un résumé imprimable d'une page pour la soutenance |
| Barres identiques pour 0,518 et 0,524 | Écarts par graine visibles, −1,2 % mis en avant | Intervalles de confiance Phase 7 à calculer côté recherche |
| Métriques non définies | Glossaire lié depuis chaque métrique, sens de lecture partout | Glossaire long sur mobile (dépliable possible) |
| Temporel : « l'effet varie » | « Gain non démontré » + où, pourquoi, quelle décision | Aucune nouvelle donnée : la question reste ouverte scientifiquement |
| `[0,0000 ; 0,0074]` pour une dégradation robuste | `[+0,00002 ; +0,00741]` + statut « dégradation robuste » | — |
| Aucun repère de taille | Effet du temps comparé à DKT et au contrôle classique | — |
| Canvas sans interaction | SVG redessinés à la largeur, infobulles clavier | Pas de mode sombre (le site n'en a pas) |

## Vérification

- `python -m pytest` : 539 réussis, 3 ignorés.
- `tests/browser/living_e2e.cjs` (16 scénarios, dont les sélecteurs du Laboratoire), `learner_e2e.cjs` (12), `simulation_e2e.cjs` (6) : tous réussis.
- Captures à 390, 768 et 1280 px, sans débordement horizontal ; chiffres affichés recoupés avec `docs/TEMPORAL_INTELLIGENCE_LAB.md`, `docs/PHASE7_REPORT.md` et les JSON sources.

Avant / après du Temporal Intelligence Lab :

![Temporal avant](assets/lab-ux/temporal-avant.jpg)
![Temporal après](assets/lab-ux/temporal-apres.jpg)
