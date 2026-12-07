# Procédure de raccordement multimodal O08 (runbook)

Rédigé pendant la finalisation Claude du 7 décembre 2026. Le code de raccordement a été écrit par Codex ; la finalisation a ajouté le contrôle chiffré, les gardes de provenance et les tests. Rien dans cette procédure n'a encore été exécuté avec les vrais poids du collègue : **ils ne sont pas présents sur cette machine** (`/api/multimodal/producers` renvoie `checkpoint_missing`).

## 1. État de départ vérifiable

```powershell
curl http://127.0.0.1:8793/api/multimodal/producers
```

| Producteur | État actuel | Ce qui manque |
|---|---|---|
| Partition (OMR du collègue) | `symbolic_connector_ready` ; transcriptions optiques testées en `review_required` ; 4 références « métadonnées du PDF » | Une référence symbolique complète (MusicXML/MIDI du collègue ou transcription relue) **et** un tempo vérifié depuis la noire 0, pour chaque fragment F1–F4 |
| Coordination (GraphNet du collègue) | `checkpoint_missing`, 0/88 essais avec coordination réelle | Le fichier de poids `.pt`, son `config.json` de prétraitement, son SHA-256, et une fenêtre de contrôle avec ses décalages enregistrés |
| O08 (GRU) | v1 complet, H et HS entraînés, HC/HSC en abstention | Rien : HC/HSC s'entraîneront automatiquement à l'étape 5 |

## 2. Fichiers à fournir

1. **Poids** : `--checkpoint chemin\model.pt`, `--config chemin\config.json` (SR_M = 16000, HOP = 160, N_MELS = 64, CTX_MS = 600 doivent correspondre), `--sha256 <empreinte>` (recommandé). Chargement `weights_only=True` et `strict=True` : une seule clé manquante bloque.
2. **reference-map.json** : un objet par fragment.
   ```json
   {"F1": {"source": "refs/F1.musicxml", "kind": "symbolic", "tempo_verified": true,
           "provenance": "MusicXML fourni par le collègue OMR le JJ/MM, relu mesure par mesure par …"}}
   ```
   Pour une transcription optique acceptée : ajouter `"optical_analysis": "refs/F1-analysis.json"` et `"source"` = le PDF. Sans `tempo_verified` **et** sans `provenance`, la procédure s'arrête (`reference_not_accepted`).
3. **alignment-map.json** : une entrée par essai (`P001_T1_3D_F1`, …, 88 clés).
   ```json
   {"P001_T1_3D_F1": {"audio": "runtime/multimodal/audio/P001_T1_3D_F1.wav", "part_id": "P1",
     "origin_s": 2.35, "window_starts_s": [2.35, 6.35], "reference_revision": "<revision affichée par import_reference>",
     "confirmed": true, "evidence": "Première attaque repérée à l'oreille et sur le spectrogramme par …"}}
   ```
   Une estimation DTW seule est refusée (`ambiguous_correspondence`). Le diagnostic chroma/DTW affiché dans le laboratoire est **une aide à la relecture, pas une origine validée**.
4. **control.json** : même format qu'une entrée d'alignement, plus `"fragment"`, `"expected_offsets_ms"` (décalages recopiés depuis le `predictions_validation.csv` du collègue pour **la même fenêtre**) et `"tolerance_ms"` (1,0 par défaut).

## 3. Commande unique

```powershell
$env:PYTHONPATH="."; $env:OMP_NUM_THREADS="2"; $env:MKL_NUM_THREADS="2"
..\.venv\Scripts\python.exe scripts\connect_coordination.py `
  --checkpoint D:\collegue\graphnet.pt --config D:\collegue\config.json --sha256 <sha> `
  --reference-map refs\reference-map.json --alignment-map refs\alignment-map.json --control refs\control.json `
  --output artifacts\multimodal\coordination-connected-r1
```

## 4. Étapes et codes d'arrêt (journal `connection-status.json`)

| Étape | Réussite | Arrêts possibles |
|---|---|---|
| 0. Sortie | dossier sous `artifacts/multimodal` | `output_outside_artifacts` |
| 1. checkpoint | `loaded` + sha256 | fichier absent, sha différent, clé manquante (`validation_failed`) |
| 2. références | — | `confirmed_reference_required`, `reference_not_accepted` |
| 3. original_control | `verified`, écart max ≤ tolérance | `control_reference_missing`, `control_mismatch`, `observation_not_real` |
| 4. dataset | nouveau fichier `<sortie>-dataset-with-coordination.json` (l'ancien n'est jamais remplacé) | `alignment_missing`, `observation_unavailable`, `observation_not_real`, `reference_revision_mismatch`, `manifest_invalid` |
| 5. experiments | protocole v1 inchangé, conditions H, HS, HC, HSC | — |
| 6. laboratory | `active.json` basculé atomiquement | — |

Tout arrêt écrit `{"stage": "blocked", "status": <code>}` et renvoie le code 2. Une deuxième exécution avec le même nom de sortie est refusée.

## 5. Vérifications après raccordement

```powershell
curl http://127.0.0.1:8793/api/multimodal/producers   # coordination : genuine_features_available, trained_model_loaded=true
..\.venv\Scripts\python.exe -m pytest -q tests\test_multimodal_finalisation.py tests\test_multimodal.py tests\test_multimodal_api.py
node tests\browser\multimodal_e2e.cjs ; node tests\browser\multimodal_final_e2e.cjs
```

Le test navigateur final lit l'état réel : il attend « Coordination réelle » si le checkpoint est chargé, « Checkpoint coordination manquant » sinon.

## 6. Ce qu'il ne faut pas faire

* Ne pas ré-entraîner ni affiner le GraphNet du collègue ; ne pas convertir ses poids.
* Ne pas deviner une origine temporelle, ni remplacer une note manquante par une valeur.
* Ne pas comparer HC à H sur une autre partition des personnes : le protocole LOPO, les graines et les hyperparamètres v1 sont réutilisés tels quels.
* Ne pas annoncer un bénéfice de la coordination avant d'avoir lu l'intervalle par personne : 11 personnes, intervalles larges.

## 7. Retour arrière

Supprimer `runtime/multimodal/active.json` remet le laboratoire sur v1 (`source: default_v1`). Les dossiers `artifacts/multimodal/<sortie>` restent pour la traçabilité.
