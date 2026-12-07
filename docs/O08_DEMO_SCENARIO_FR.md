# Scénario de démonstration O08 (8 minutes)

## Préparation (la veille, 5 minutes)

```powershell
cd C:\Users\moall\Documents\Codex\2026-12-06\new-chat\implementation\declic-axis7
$env:PYTHONPATH="."; $env:OMP_NUM_THREADS="2"; $env:MKL_NUM_THREADS="2"; $env:PYTHONUTF8="1"
$env:NUMBA_CACHE_DIR="..\numba-cache"; $env:DECLIC_OMR_ROOT="..\..\integration-feasibility\omr-original"
..\.venv\Scripts\python.exe -B -m uvicorn axis7.server:app --host 127.0.0.1 --port 8793
```

Ouvrir `http://127.0.0.1:8793/web/multimodal.html`. Vérifier : la prévision de P001 s'affiche, l'aperçu de la partition est visible, l'audio a une durée. Plan B si la machine refuse : captures `evidence/browser/final-desktop.png` et `final-mobile.png`.

## Déroulé

| Temps | Action à l'écran | Phrase à dire |
|---|---|---|
| 0:00 | Haut de page, bandeau PD | « PD mesure la ressemblance du geste avec un avatar expert, pas une note de maîtrise. » |
| 0:40 | Section « Chaîne » et tableau des raccordements | « Ces états sont lus en direct : partition prête mais aucune OMR acceptée, coordination en attente des poids, O08 complet pour H et HS. » |
| 1:40 | Séquence P001, 3D, curseur sur 3 essais | « La prévision n'utilise que les trois essais à gauche. Le modèle de P001 n'a jamais vu P001. » |
| 2:20 | Curseur à 1 puis 3 | « Si je retire des essais, l'historique et la prévision changent ; le futur n'est jamais visible. » |
| 2:50 | « Révéler le résultat réel » | « Prévu 0,1223, observé 0,1209. La persistance avait 0,1208 : encore plus proche. » |
| 3:30 | Information = HC | « Sans coordination réelle, le système s'abstient. Il n'invente pas de valeur. » |
| 4:00 | Partition PNG + audio élève + audio expert + diagnostic d'alignement | « Même participant, même fragment, fichiers vérifiés par empreinte. L'alignement est une estimation non validée. » |
| 5:00 | Trace du GRU, ouvrir les équations | « Activations exactes des portes r, z, n et de l'état h du checkpoint évalué. » |
| 6:00 | Résultats, graines, post-hoc, participants | « Persistance 0,0257, GRU-H 0,0360 ± 0,0064 sur trois graines. Tous les écarts post-hoc sont en faveur de la persistance. » |
| 7:00 | Étude temporelle | « Six entraînements Yousician : ajouter les intervalles ne change rien de mesurable. » |
| 7:30 | Limites | « L'intégration est démontrée ; le bénéfice prédictif du Deep Learning ne l'est pas. Voici exactement ce qui manque. » |

## Si une question coince

Répondre avec la section correspondante de `O08_SOUTENANCE_QR_FR.md`, et ouvrir la « Provenance » brute (JSON de l'API) pour montrer checkpoint, protocole et personnes.
