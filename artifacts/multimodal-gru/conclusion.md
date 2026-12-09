# Conclusion automatique — données synthétiques uniquement

Comparaison complète : 1000 apprenants ; 22747 tentatives de test ; 2 initialisation(s) sur un split fixe.

Meilleur des quatre modèles principaux : **MultimodalGRU** (Log-loss moyenne 0.47272). Contrôle ML inclus : meilleur global **MultimodalGRU**.

Les graines concernent les poids neuronaux : Elo et ML sont déterministes et ne constituent pas des répétitions indépendantes.

Multimodal vs Elo : réduction de Log-loss +0.05816 (+10.96 %), IC bootstrap apprenants [+0.05266, +0.06311].

Multimodal vs EnhancedGRU : réduction de Log-loss +0.00631 (+1.32 %), IC bootstrap apprenants [+0.00494, +0.00781].

Multimodal vs TimeAwareGRU : réduction de Log-loss +0.00603 (+1.26 %), IC bootstrap apprenants [+0.00432, +0.00784].

Multimodal vs ML_all : réduction de Log-loss +0.00652 (+1.36 %), IC bootstrap apprenants [+0.00363, +0.00900].

La fusion est favorable dans ce monde simulé. Son avantage doit être confronté au contrôle ML, aux sous-groupes et aux intervalles ; aucune preuve de généralisation humaine.

Enhanced→Time→Multi mélange ajout de caractéristiques et extension paramétrique ; ML_all aide à évaluer le bénéfice architectural sans l’isoler parfaitement.

Les contrefactuels de réponses/coordination modifient les observations à état caché constant : une grande amplitude n’est pas une amélioration prouvée. L’inactivité agit sur l’oubli ; consulter ses erreurs oracle et la calibration naturelle.

Un seul simulateur A, un seul split, oracle Monte-Carlo bruité, absence d’apprenants réels. Validation synthétique uniquement. Aucune intégration automatique.

Durée totale mesurée du script : 1.81 minutes. Inférence : noyau de prédiction en batch, hors encodage et chargement.