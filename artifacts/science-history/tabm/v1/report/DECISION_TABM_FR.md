# DÉCLIC — sélection finale TabM

**Travail incomplet : ne pas choisir l’architecture finale à partir de ces résultats partiels.**

Les moyennes sur seeds mesurent la variabilité d’optimisation sur les mêmes apprenants. Elles ne représentent pas trois populations indépendantes. MAE et log-loss : plus faible = meilleur. Aucune MAE n’est une accuracy.

Provenance SingPAD : 0,51792152 est le résultat phase7 du GRU au seed42, pas sa moyenne sur trois seeds. La moyenne phase7 est recalculée depuis les trois JSON originaux, séparément de la phase6. Le résumé phase6 des modèles sélectionnés peut mélanger DKT et EnhancedGRU ; il ne remplace pas la série de chaque architecture.

**SingPAD : résultats TabM encore indisponibles.**

C — validation sélectionnée — performance — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| performance | mae 0.062290 ± 0.002346 (3 répétition(s)) |
| mt_direct | mae 0.062988 ± 0.002237 (3 répétition(s)) |
| mt_derived | mae 0.063516 ± 0.002336 (3 répétition(s)) |

C — validation sélectionnée — performance — aggregate

| Modèle | Résultat |
|---|---|
| tabm/embedded | mae 0.060066 (1 répétition(s)) |
| tabm/plain | mae 0.061505 (1 répétition(s)) |
| forest/0 | mae 0.063107 (1 répétition(s)) |
| forest/1 | mae 0.063193 (1 répétition(s)) |
| histgb/1 | mae 0.063502 (1 répétition(s)) |
| histgb/0 | mae 0.063824 (1 répétition(s)) |
| ridge/1 | mae 0.063913 (1 répétition(s)) |
| ridge/0 | mae 0.064722 (1 répétition(s)) |

C — validation sélectionnée — performance — ordered

| Modèle | Résultat |
|---|---|
| forest/0 | mae 0.062770 (1 répétition(s)) |
| ridge/1 | mae 0.097625 (1 répétition(s)) |
| ridge/0 | mae 0.116451 (1 répétition(s)) |

C — validation sélectionnée — skills — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| skills | mae 0.066862 ± 0.000660 (3 répétition(s)) |
| mt_derived | mae 0.076582 ± 0.005131 (3 répétition(s)) |
| mt_direct | mae 0.077248 ± 0.002041 (3 répétition(s)) |

C — validation sélectionnée — success — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| success | log_loss 0.118285 ± 0.009700 (3 répétition(s)) |
| mt_direct | log_loss 0.127205 ± 0.004261 (3 répétition(s)) |
| mt_derived | log_loss 0.130749 ± 0.002681 (3 répétition(s)) |

C — validation sélectionnée — weakness — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| mt_derived | f1_macro_labels 0.548407 ± 0.057127 (3 répétition(s)) |
| mt_direct | f1_macro_labels 0.539525 ± 0.006934 (3 répétition(s)) |
| weakness | f1_macro_labels 0.506358 ± 0.054329 (3 répétition(s)) |

C — validation sélectionnée — weakness_derived — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| skills | f1_macro_labels 0.624739 ± 0.025257 (3 répétition(s)) |
| mt_direct | f1_macro_labels 0.551128 ± 0.026490 (3 répétition(s)) |
| mt_derived | f1_macro_labels 0.548407 ± 0.057127 (3 répétition(s)) |

E — validation sélectionnée — performance — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| mt_derived | mae 0.066421 ± 0.004714 (3 répétition(s)) |
| mt_direct | mae 0.067170 ± 0.003653 (3 répétition(s)) |
| performance | mae 0.067547 ± 0.002920 (3 répétition(s)) |

E — validation sélectionnée — skills — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| skills | mae 0.074992 ± 0.000353 (3 répétition(s)) |
| mt_derived | mae 0.081777 ± 0.005958 (3 répétition(s)) |
| mt_direct | mae 0.084462 ± 0.005513 (3 répétition(s)) |

E — validation sélectionnée — success — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| success | log_loss 0.101812 ± 0.004859 (3 répétition(s)) |
| mt_direct | log_loss 0.108586 ± 0.004358 (3 répétition(s)) |
| mt_derived | log_loss 0.112691 ± 0.004566 (3 répétition(s)) |

E — validation sélectionnée — weakness — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| mt_derived | f1_macro_labels 0.520519 ± 0.048113 (3 répétition(s)) |
| mt_direct | f1_macro_labels 0.510450 ± 0.036809 (3 répétition(s)) |
| weakness | f1_macro_labels 0.438907 ± 0.041515 (3 répétition(s)) |

E — validation sélectionnée — weakness_derived — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| skills | f1_macro_labels 0.573830 ± 0.022140 (3 répétition(s)) |
| mt_derived | f1_macro_labels 0.520519 ± 0.048113 (3 répétition(s)) |
| mt_direct | f1_macro_labels 0.497131 ± 0.073151 (3 répétition(s)) |

F — validation sélectionnée — performance — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| mt_direct | mae 0.079835 ± 0.001330 (3 répétition(s)) |
| performance | mae 0.080453 ± 0.001840 (3 répétition(s)) |
| mt_derived | mae 0.081613 ± 0.002388 (3 répétition(s)) |

F — validation sélectionnée — skills — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| skills | mae 0.049390 ± 0.000609 (3 répétition(s)) |
| mt_derived | mae 0.051791 ± 0.000129 (3 répétition(s)) |
| mt_direct | mae 0.052040 ± 0.002239 (3 répétition(s)) |

F — validation sélectionnée — skills — aggregate

| Modèle | Résultat |
|---|---|
| tabm/plain | mae 0.049105 (1 répétition(s)) |

F — validation sélectionnée — success — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| mt_direct | log_loss 0.493531 ± 0.008936 (3 répétition(s)) |
| mt_derived | log_loss 0.494291 ± 0.005314 (3 répétition(s)) |
| success | log_loss 0.500389 ± 0.015100 (3 répétition(s)) |

F — validation sélectionnée — weakness — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| weakness | f1_macro_labels 0.990272 ± 0.001007 (3 répétition(s)) |
| mt_derived | f1_macro_labels 0.989684 ± 0.003032 (3 répétition(s)) |
| mt_direct | f1_macro_labels 0.985613 ± 0.001018 (3 répétition(s)) |

F — validation sélectionnée — weakness_derived — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| skills | f1_macro_labels 0.990829 ± 0.003609 (3 répétition(s)) |
| mt_derived | f1_macro_labels 0.989684 ± 0.003032 (3 répétition(s)) |
| mt_direct | f1_macro_labels 0.987358 ± 0.002020 (3 répétition(s)) |

F ancien /1000 — confirmation historique déjà consultée — skills — GRU ordered sequence HSCT

| Modèle | Résultat |
|---|---|
| HistGB | mae 0.050337 (1 répétition(s)) |
| GRU supervisé | mae 0.051631 (1 répétition(s)) |

SingPAD phase6 — test historique consulté — success — historical dkt

| Modèle | Résultat |
|---|---|
| dkt | log_loss 0.518132 ± 0.004895 (3 répétition(s)) |

SingPAD phase6 — test historique consulté — success — historical enhanced_gru

| Modèle | Résultat |
|---|---|
| enhanced_gru | log_loss 0.517681 ± 0.005356 (3 répétition(s)) |

SingPAD phase6 — test historique consulté — success — historical item_attention

| Modèle | Résultat |
|---|---|
| item_attention | log_loss 0.517697 ± 0.004182 (3 répétition(s)) |

SingPAD phase7 — test historique consulté — success — historical attention

| Modèle | Résultat |
|---|---|
| attention | log_loss 0.518210 ± 0.005234 (3 répétition(s)) |

SingPAD phase7 — test historique consulté — success — historical gru

| Modèle | Résultat |
|---|---|
| gru | log_loss 0.517819 ± 0.005517 (3 répétition(s)) |

SingPAD phase7 — test historique consulté — success — historical no_concept_embedding

| Modèle | Résultat |
|---|---|
| no_concept_embedding | log_loss 0.521239 ± 0.003325 (3 répétition(s)) |

SingPAD phase7 — test historique consulté — success — historical past_gaps

| Modèle | Résultat |
|---|---|
| past_gaps | log_loss 0.518182 ± 0.005529 (3 répétition(s)) |

SingPAD phase7 — test historique consulté — success — historical recent3

| Modèle | Résultat |
|---|---|
| recent3 | log_loss 0.521618 ± 0.004493 (3 répétition(s)) |

SingPAD phase7 — test historique consulté — success — historical unordered

| Modèle | Résultat |
|---|---|
| unordered | log_loss 0.520368 ± 0.005311 (3 répétition(s)) |

SingPAD phase7 — test historique consulté — success — historical9 features

| Modèle | Résultat |
|---|---|
| ML choisi sur validation | log_loss 0.524188 ± 0.004712 (3 répétition(s)) |

StandardGRU HSCT : N/A, jamais entraîné dans cette condition historique. Ses résultats H ne sont pas mélangés à HSCT. Les contrôles MLP TabM n’ont qu’un seed ; leurs écarts ne disposent pas d’une moyenne sur trois seeds.

Les résultats complets (RMSE, biais, quantiles, compétences par dimension, corrélations, faiblesses, calibration, temps, taille et mémoire) restent dans chaque complete.json/result.json et dans les prédictions sauvegardées. La mémoire rapportée est le pic cumulé du processus, pas une mesure isolée par architecture.

Décision : Sélection finale en attente : exécutions et/ou confirmation manquantes.

Le multitâche reste clôturé. Aucune correction architecturale n’a été introduite. Aucun modèle synthétique n’alimente un profil réel. Les contributions OMR/coordination et l’UX restent inchangées.