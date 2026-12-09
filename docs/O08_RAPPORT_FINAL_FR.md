# O08 multimodal — rapport final de finalisation (7 décembre 2026)

## En bref

La chaîne O08 est intégrée et vérifiable de bout en bout pour l'historique (H) et le contexte initial de partition (HS) sur Violin AR (11 violonistes, 88 essais). Le Deep Learning **ne bat pas** la persistance : 0,0257 de MAE pour « répéter le dernier PD » contre 0,0360 ± 0,0064 pour le GRU-H sur trois graines. Les conditions avec coordination (HC, HSC) restent en abstention : les poids du collègue ne sont pas sur la machine. Aucune transcription OMR n'a été acceptée.

## Ce qui est livré

| # | Livrable | Emplacement |
|---|---|---|
| 1 | Code | `axis7/multimodal/` (dont `analysis.py` nouveau), `scripts/` |
| 2 | Adaptateurs testés | `omr_adapter.py`, `coordination_adapter.py`, `fusion.py` |
| 3 | Datasets préparés | `runtime/multimodal/dataset.json` (SHA `e8a0e7da…`), aperçus PNG |
| 4 | Contrats | `contracts.py` |
| 5 | Pipelines | `experiment.py`, `connect_coordination.py`, `run_finalisation_analyses.py` |
| 6 | Modèles entraînés | v1 (66 checkpoints), réplique r1 (66), temporel (19 fichiers) — hors git, hachés dans `docs/multimodal/ARTIFACT_MANIFEST.json` |
| 7 | Résultats mesurés | `artifacts/multimodal/violin-ar-20261207-v1`, `finalisation-20261207`, `temporal-verification.json` |
| 8 | Tests et journaux | `tests/`, `../evidence/` |
| 9 | Laboratoire | `web/multimodal.html` |
| 10 | Guide pédagogique | `docs/O08_GUIDE_PEDAGOGIQUE_FR.md` |
| 11 | Scénario de démonstration | `docs/O08_DEMO_SCENARIO_FR.md` |
| 12 | Procédure de raccordement | `docs/MULTIMODAL_RUNBOOK.md` |
| 13 | Matrice de traçabilité | `docs/O08_TRACABILITE.md` |
| 14 | Rapport final | ce fichier ; Q&R : `docs/O08_SOUTENANCE_QR_FR.md` |

## Résultats (test principal : 22 prévisions T4, 11 personnes)

| Modèle | MAE |
|---|---:|
| Persistance | 0,0257 |
| Arbres H | 0,0284 |
| GRU-H (42 / 43 / 44) | 0,0324 / 0,0435 / 0,0322 — moyenne 0,0360 ± 0,0064 |
| GRU-HS (42 / 43 / 44) | 0,0364 / 0,0380 / 0,0498 — moyenne 0,0414 ± 0,0073 |
| Ridge H | 0,0437 |
| Constante | 0,0462 |

Comparaisons post-hoc avec la persistance (bootstrap par personne, 10 000 tirages) : tous les écarts sont en faveur de la persistance ; GRU-H s42 +0,0067 [−0,0081 ; +0,0245]. Étude temporelle Yousician (6 entraînements) : effet des intervalles passés −0,00004 de MAE, signe variable : neutre.

## Vérifications

* Réplique v1 dans un nouveau dossier : 792/792 prédictions identiques au bit près.
* Recalcul du résumé v1 depuis les prédictions : écart 0,0.
* Étude temporelle : écart maximal avec la Phase 7 de 9,1 × 10⁻¹⁰.
* Tests Python de finalisation : 19/19. Régression complète : 615 tests réussis en 352 s (`../evidence/final-full-suite.log`).
* Navigateur : 9/9 contrôles de finalisation, 14/14 contrôles Codex (bureau et mobile 390 px).
* Dépôt original `outputs/declic-axis7` : HEAD `f6dc3813…` et `git status` identiques avant et après.

## Limites

11 personnes ; pas de dates sur Violin AR ; PD = ressemblance gestuelle ; aucune OMR acceptée ; coordination non raccordée ; alignement audio non validé ; trois graines ≠ trois cohortes ; comparaisons avec la persistance non pré-enregistrées.
