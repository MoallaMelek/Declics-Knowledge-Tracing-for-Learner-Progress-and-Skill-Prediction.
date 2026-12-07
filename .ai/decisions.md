# Décisions

| Date | Décision | Raison | Par |
|---|---|---|---|
| 2026-12-07 (v1) | Protocole LOPO pré-enregistré, graines 42/43/44, comparaisons pré-déclarées sur la graine 42 | Éviter tout ajustement après coup | Codex |
| 2026-12-07 (v1) | HC/HSC en abstention sans poids réels | Aucune valeur de substitution | Codex |
| 2026-12-07 | Variabilité des graines et erreurs par participant **recalculées depuis les prédictions v1**, sans réentraînement ; post-hoc étiqueté, bootstrap rng 20261208 (distinct de 20261207) | Demande du coordinateur ; ne pas toucher v1 | Claude |
| 2026-12-07 | Réplique v1 dans un **nouveau** dossier `violin-ar-20261207-replica-r1` (792/792 identiques) | Prouver la reproductibilité sans écraser v1 | Claude |
| 2026-12-07 | Raccordement : contrôle chiffré obligatoire (`expected_offsets_ms`, tolérance 1 ms), refus de toute observation non `real`, sortie confinée à `artifacts/multimodal` | Un checkpoint chargé n'est pas un checkpoint validé | Claude |
| 2026-12-07 | Partition affichée en PNG rendu depuis le PDF original (hash vérifié), libellée « pas une sortie OMR » | L'iframe PDF était noire ; ne pas suggérer un résultat OMR | Claude |
| 2026-12-07 | Diagnostic chroma/DTW affiché comme estimation non validée | 0/88 alignements vérifiés note à note | Claude |
| 2026-12-07 | Aucune revendication de gain temporel | −0,00004 de MAE, signe variable selon la graine | Claude |
| 2026-12-07 | Checkpoints `.pt` et `prepared.json.gz` multimodaux hors git, hachés dans `docs/multimodal/ARTIFACT_MANIFEST.json` | Règle utilisateur : ne pas commiter de modèles | Claude |
