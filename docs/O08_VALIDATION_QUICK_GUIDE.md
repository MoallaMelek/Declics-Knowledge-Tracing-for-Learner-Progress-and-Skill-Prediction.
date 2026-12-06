# O08 — Guide de validation rapide

Ce guide résume l'état publié du projet après la refonte du Laboratoire (PR #19). Il ne constitue ni une nouvelle expérience ni une preuve d'intégration des autres axes.

## Démonstration en cinq étapes

1. Lancer l'application avec `Launch.ps1 -Open` selon le [guide Windows](START_WINDOWS.md) et vérifier que le serveur est prêt.
2. Ouvrir **Laboratoire** : expliquer la cible de chaque base et le verdict réseau contre contrôle, avant de présenter les chiffres.
3. Dans **Rejeu O08**, sélectionner un parcours de recherche disponible. Montrer l'historique observé, puis la prévision et son reçu avant de révéler le résultat réel. Revenir en arrière pour montrer la séparation temporelle.
4. Dans **Temporal Intelligence Lab**, montrer les trois écarts appariés et leurs intervalles de confiance. Expliquer pourquoi un gain moyen faible ne suffit pas à justifier une promotion.
5. Dans **Séance** puis **Parcours**, distinguer la prévision du modèle de référence sur les données de l'utilisateur et celle du réseau entraîné sur les données de recherche.

## Ce que les expériences permettent de dire

| Source | Cible | Conclusion à défendre |
|---|---|---|
| SingPAD | Réussite d'une note de chant | Avantage modeste du réseau sur les contrôles de la Phase 7 ; les trois découpages ne constituent pas trois corpus indépendants. |
| Yousician | Score continu du prochain jour actif | Ne pas interpréter le score comme une probabilité ; ne pas annoncer un avantage général du réseau. |
| AMME | Similarité mélodique du prochain bloc | Résultat de recherche, sans promotion du nouveau modèle. |
| Étude temporelle SingPAD | Log-loss sur les mêmes cibles de test | Deux écarts favorables sur trois, mais les trois intervalles principaux incluent zéro : gain non démontré. |
| Élèves virtuels | Réponses simulées | Comparaison contrôlée Elo/GRU, pas une validation sur de vrais élèves. |

## Frontière entre O08 et les autres axes

O08 exploite un historique de mesures pour décrire les compétences et prévoir une cible future. Les mesures d'analyse musicale restent sous la responsabilité de leurs producteurs. Avant d'affirmer une intégration, il faut disposer des contrats d'entrée/sortie exécutables, des unités, d'une correspondance de compétences et d'une vérification de la chronologie. Un adaptateur ne démontre pas à lui seul un transfert de domaine ni un gain prédictif.

## Questions à vérifier en direct

- Le résultat révélé a-t-il été exclu des entrées de la prévision ?
- Quelle cible, quelle unité et quel modèle sont affichés ?
- Le contrôle classique et le réseau sont-ils comparés sur les mêmes exemples ?
- Les données indisponibles entraînent-elles un diagnostic ou une abstention plutôt qu'une valeur inventée ?
- Une conclusion affichée repose-t-elle sur des observations réelles, un rejeu, ou une simulation ?

## Sources et preuves

- [Rapport Phase 7](PHASE7_REPORT.md) et [résultats](PHASE7_RESULTS.md).
- [Audit du Laboratoire](LAB_UX_AUDIT.md).
- [Étude temporelle](TEMPORAL_INTELLIGENCE_LAB.md).
- [Audit des entrées de la Phase 10](PHASE10_MODEL_AUDIT.md).
- [Étude de simulation](PHASE11_SIMULATION_REPORT.md).
- [CI de la fusion PR #19](https://github.com/MoallaMelek/Declics-Knowledge-Tracing-for-Learner-Progress-and-Skill-Prediction./actions/runs/47581740561) : succès constaté le 6 décembre 2026. Cette vérification concerne la révision fusionnée, pas une nouvelle exécution locale de la démonstration.
