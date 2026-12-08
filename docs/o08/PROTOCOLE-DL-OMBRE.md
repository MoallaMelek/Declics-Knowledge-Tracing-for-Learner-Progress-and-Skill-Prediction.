# Protocole fixé avant calcul : réseau DÉCLIC en mode ombre

Écrit le 8 décembre 2026, **avant** tout calcul du réseau sur l'historique réel d'un apprenant. Ce fichier est commité avant les résultats.

## Ce qui était déjà connu au moment d'écrire

L'étude synthétique `artifacts/simulation/sim-2026-11` (apprenants simulés faisant les vrais exercices) a été lue : le GRU y est légèrement meilleur qu'Elo avec environ 200 apprenants d'entraînement ou plus, moins bon avec 50, et l'entraînement à 40 époques ne change pas la conclusion. Aucun nouvel entraînement n'est donc lancé.

## Modèle utilisé

- Les cinq EnhancedGRU de la validation croisée A1 (`models/A1-fold0` à `A1-fold4`), entraînés uniquement sur des apprenants simulés.
- Prévision = **moyenne** des cinq probabilités. L'écart entre le minimum et le maximum est affiché comme désaccord entre modèles, pas comme un intervalle de confiance.
- Aucun choix de modèle ne dépend des résultats sur un apprenant réel.

## Abstention

Le réseau ne répond pas si :

1. la question demandée (exercice, niveau et, pour la mesure de seuil, écart) est absente du vocabulaire des cinq modèles ;
2. l'apprenant a moins de 5 réponses antérieures ;
3. un fichier de modèle est absent ou son empreinte ne correspond pas à sa configuration ;
4. PyTorch n'est pas disponible.

Précision ajoutée avant tout calcul sur l'historique réel : les cinq vocabulaires diffèrent légèrement (48 à 50 questions connues). La condition 1 est appliquée au sens le plus strict : la question doit être connue des cinq modèles.

## Effet sur le produit

Aucun. Les séances, la difficulté et les recommandations restent décidées par les règles et la formule `declic-elo-v1`. La prévision du réseau est affichée comme expérimentale et enregistrée à côté de la réponse observée.

## Contrôle externe sur l'historique réel (rétrospectif)

- Population : les réponses enregistrées d'un seul apprenant (copie de la base), dans l'ordre. Chaque prévision n'utilise que les réponses antérieures.
- Comparaison principale : réseau, Elo (valeur calculée et enregistrée au moment de la question) et taux naïf, sur les questions où les trois répondent.
- Métrique principale : perte logarithmique, car on évalue des probabilités de réussite et elle pénalise les erreurs confiantes. Secondaires : Brier, AUC ROC, exactitude et exactitude équilibrée au seuil 0,5, matrice de confusion, erreur de calibration sur 10 intervalles.
- Incertitude : rééchantillonnage des séances (2 000 tirages). Il décrit la variabilité chez cette personne seulement.
- Règle de lecture : quel que soit le résultat, une seule personne ne valide ni n'invalide le réseau. Aucune décision produit n'en découle.

## Suite prospective

Les prévisions faites à partir de maintenant, avant la réponse, sont stockées avec la version du modèle. Une évaluation ne sera interprétable qu'avec de nombreux apprenants réels consentants (l'étude synthétique suggère un ordre de grandeur d'au moins 200 pour que le réseau dépasse Elo ; ce chiffre vient d'une simulation et ne remplace pas une mesure).
