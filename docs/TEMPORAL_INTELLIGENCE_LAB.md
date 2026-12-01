# DÉCLIC O08 · Effet du temps de reprise

Dans l’application, ouvrez **Laboratoire → Temporal Intelligence Lab**. La page existe à l’adresse locale `/web/temporal.html` et suit les styles partagés de DÉCLIC.

## Résultats sur SingPAD

| Graine | EnhancedGRU | EnhancedGRU temporel | Δ log-loss | IC 95 % apparié |
|---|---:|---:|---:|---|
| 42 | 0,519342 | 0,519098 | −0,000244 | [−0,001088 ; 0,000618] |
| 17 | 0,523378 | 0,523522 | +0,000143 | [−0,000776 ; 0,001126] |
| 83 | 0,512666 | 0,512148 | −0,000517 | [−0,001649 ; 0,000573] |

Une log-loss plus faible correspond à de meilleures probabilités sur les cibles évaluées. Le GRU temporel donne un score légèrement inférieur sur deux partitions. Les trois intervalles incluent zéro, y compris lorsqu’on restreint l’évaluation aux pauses d’au moins 30 jours.

## Protocole

Les modèles ont été évalués sur les mêmes notes des groupes de test, avec séparation par élève à 70/15/15. Le vocabulaire des exercices et les a priori du contrôle sont ajustés sur train. Le choix du checkpoint et du contrôle classique utilise la validation. Chaque intervalle apparié rééchantillonne les élèves 1 500 fois. Les trois tirages de partition utilisent le même corpus et peuvent se recouvrir.

Le GRU temporel ajoute la pause écoulée, l’ancienneté par compétence, la pratique des sept jours précédents et les masques de disponibilité. `create_time` sert d’approximation rétrospective de l’heure de la requête. La collecte de cette heure à l’ouverture de l’exercice reste à vérifier pour un usage prospectif. Les variantes avec décroissance ou attention temporelle et les ablations individuelles de fréquence et d’ancienneté restent exploratoires sur la graine 42.

## Lire l’interface

- Les graphiques de données montrent des agrégats. L’évaluation du modèle concerne SingPAD. Yousician donne des jours actifs relatifs. AMME permet de situer des blocs ordonnés.
- Les scénarios du curseur utilisent quatre historiques synthétiques fixés à la main avec un exercice inconnu. Les deux checkpoints SingPAD ont calculé chaque point publié. Le curseur signale les durées hors de la plage d’entraînement.
- La comparaison sur le test concerne des observations réelles agrégées. Elle mesure la valeur prédictive de ces variables sous ce protocole. Démontrer un effet causal de l’oubli nécessiterait une autre collecte.

Le dépôt publie les métriques agrégées, les intervalles et les points synthétiques nécessaires à l’interface. Les entrées préparées, les identifiants, les historiques individuels et les poids de cette expérience restent hors du dépôt.
