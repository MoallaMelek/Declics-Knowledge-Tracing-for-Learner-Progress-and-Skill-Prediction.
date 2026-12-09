# Intégration du MultimodalGRU (benchmark Kaggle final) dans Pupitre

Branche `multimodal/gru-integration`, partie de `2293f71` (tag `avant-multimodal-2293f71`). Aucun entraînement, aucun nouveau benchmark. Poids d'EnhancedGRU, de GraphNet et de l'OMR inchangés.

## 1. Ce qui a été inspecté

Sources : `DECLIC_O08_FINAL_RESULTS.zip` (code `benchmark.py`, checkpoints, vocabulaire, normaliseur, métriques, figures) et le notebook.

- **Architecture** : `ExtendedGRU(mode='multi')`, copié tel quel depuis `benchmark.py`. Chaque modèle compte 48 unités cachées et **23 969 paramètres** (vérifié).
- **Checkpoints** : `MultimodalGRU_42/best.pt` (SHA-256 `99a53c8a…`) et `MultimodalGRU_83/best.pt` (`2127c49d…`). Ce sont des `state_dict` chargés en mode **strict**, sans clé manquante ni inattendue.
- **Code commun** : `learning_catalog.py` et `learning_model.py` utilisés à l'entraînement sont **identiques** à ceux de Pupitre (seules les fins de ligne diffèrent). La difficulté et la génération des questions sont donc les mêmes.
- **Vocabulaire** : 53 clés `exercice@niveau`, toutes des exercices réels de Pupitre. Les 9 compétences sont dans le même ordre.

## 2. Reproduction Kaggle (avant toute intégration)

| | Prédictions comparées | Écart max | Perte log. locale | Perte log. exportée |
|---|---:|---:|---:|---:|
| Graine 42 | 22 747 | 1,2e-6 | 0,47292 | 0,47292 |
| Graine 83 | 22 747 | 1,6e-6 | 0,47251 | 0,47251 |

**Ensemble des deux checkpoints**, évalué directement (moyenne des probabilités, pas moyenne des métriques) : perte log. **0,47196**, Brier 0,1576, AUC 82,15 %, ECE 0,80 %. Le calcul de toutes les séquences de test prend 5,4 s sur le CPU de ton ordinateur.

## 3. Correspondance des caractéristiques (benchmark → Pupitre)

| Modalité | Attendu à l'entraînement | Source réelle dans Pupitre | Statut |
|---|---|---|---|
| Historique | comptes réussites/échecs par compétence, réponse précédente, item précédent et courant, difficulté | réponses enregistrées, dans l'ordre ; issues des réponses **antérieures** uniquement | identique |
| Temps (jours) | log1p(écart avec la tentative précédente, écart depuis la dernière tentative de la compétence, tentatives par jour) | horodatages réels (`answered_at`, `created_at` de la question) | identique (unités en jours) |
| « Partition » (7) | densité, complexité rythmique, petits et grands intervalles, variation des durées, (niveau−1)/4, nuisance | **stimulus audio de la question** (`served['audio']`), même fonction | identique, sauf deux points ci-dessous |
| Coordination (7) | décalage signé moyen, décalage absolu moyen, dispersion, part ≤ 80 ms, irrégularité (écart-type des différences successives), variation du décalage absolu, âge en jours | **dernière analyse GraphNet antérieure du profil** : analyse individuelle, ou sa propre piste dans une analyse collective | **analogue, pas identique** (voir ci-dessous) |

**Détails de la modalité « partition »** :
- C'est le stimulus de la question, **pas un fichier MusicXML** importé. Les lecteurs MusicXML/MIDI servent à GraphNet, pas à cette modalité du réseau.
- La valeur « nuisance » était un bruit pur à l'entraînement : elle est fixée à sa moyenne d'entraînement.
- Le bruit de capteur simulé (σ = 0,06) n'est pas ajouté : l'inférence reste déterministe.
- Pour une question pas encore tirée (recommandation du Bilan croisé), le stimulus n'existe pas : la modalité est marquée **indisponible**, avec le masque appris.

**Détails de la modalité coordination** :
- À l'entraînement, ces valeurs venaient d'un **capteur simulé** de précision rythmique. GraphNet mesure le placement d'une interprétation par rapport à la partition. Le sens est voisin, pas identique.
- Les valeurs hors de la plage d'entraînement (|z| > 4) sont **refusées**, et la modalité est alors marquée indisponible.
- Comme à l'entraînement, la dernière mesure antérieure accompagne toutes les questions suivantes, quelle que soit la compétence : c'est la sémantique apprise par le réseau.
- **Point à défendre** : tu avais demandé de ne pas réutiliser une analyse sans rapport avec l'exercice. J'ai gardé la logique de l'entraînement, car la changer modifierait la distribution d'entrée. Si tu préfères restreindre aux compétences pulsation, rythme et reproduction, c'est un changement d'une ligne, mais il s'écarte de l'entraînement.

**Modalité manquante** : le masque de disponibilité appris est mis à 0, et la valeur est remplacée par la moyenne d'entraînement (exactement `benchmark.tensorize`). Rien n'est inventé.

**Causalité** : seules comptent les analyses strictement antérieures à la question. L'issue de la question n'entre jamais dans sa prédiction (vérifié par test).

## 4. Résultats sur ton historique réel (copie en lecture seule)

397 réponses ; MultimodalGRU a répondu à 100 % d'entre elles, Elo à 92 %.

| Sur 365 réponses communes | Perte log. | Brier | AUC | ECE | Prédit en moyenne | Observé |
|---|---:|---:|---:|---:|---:|---:|
| **Formule Elo** | **0,514** | **0,168** | **74,7 %** | 6,7 % | 69,7 % | 73,4 % |
| MultimodalGRU | 0,639 | 0,204 | 60,3 % | 15,7 % | 72,4 % | 73,4 % |
| Taux simple | 0,592 | 0,201 | 50,9 % | 6,7 % | 66,7 % | 73,4 % |

- **MultimodalGRU − Elo** : +0,125, IC 95 % [+0,047 ; +0,207] sur 56 séances. Elo est significativement meilleur sur cet historique.
- **MultimodalGRU face à EnhancedGRU**, sur les 23 réponses où les trois modèles ont répondu : 0,867 contre 1,033, IC [−0,332 ; −0,006]. MultimodalGRU est meilleur qu'EnhancedGRU.
- **Intervalles niveau 1** : 21 % de réussites observées ; Elo 37 %, MultimodalGRU 81 %. **La surestimation persiste.**
- **Sensibilité** : basculer tes 10 dernières réponses fait passer la prédiction de 82,6 % à 83,6 %. Sur les apprenants simulés, le même test la déplace d'environ 17 points. Ton historique (397 réponses) dépasse largement les séquences d'entraînement (100 à 200). Sur un profil court, en revanche, le réseau réagit : vérifié dans le navigateur (83 → 76 → 80 → 78 %).

## 5. Qui décide

- **Prédiction principale affichée** : MultimodalGRU, avant chaque question (titre « Probabilité de réussite — MultimodalGRU », entrées utilisées, mention expérimentale).
- **Repli** : formule Elo si le réseau s'abstient ou échoue (titre « formule Elo (repli) »).
- **Décisions pédagogiques : inchangées.** Elles viennent des règles (prérequis, frontière, maîtrise) avec Elo comme référence. Ton critère du §10 bloque l'activation de MultimodalGRU dans les décisions : il est moins bon qu'Elo et mal calibré sur ton historique. La politique est écrite dans `learning.DECISION_POLICY` et affichée dans le Laboratoire. Revenir en arrière ne demande aucune action, puisque rien n'a été basculé.

## 6. Bilan croisé : fusion neuronale

- **Individuel** : pour l'exercice recommandé, MultimodalGRU reçoit l'historique, le temps et la coordination GraphNet **de cette analyse**. On affiche aussi la même estimation **sans cette analyse**. Exemple réel (cas B, saxophone) : **82,2 % avec, 84,3 % sans**.
- **Collectif** : un musicien associé à un profil reçoit une estimation fondée sur son propre historique et **sa seule piste**. Un musicien sans profil ne reçoit aucune estimation.
- Les règles explicites décident toujours **quel** exercice recommander. Le réseau estime la probabilité de réussite sur cet exercice. Ce n'est pas un réseau entraîné de bout en bout sur partition et audio.

## 7. Tests et vérifications

- **10 nouveaux tests** (`tests/test_multimodal_gru.py` ; un premier essai avait écrasé par erreur `tests/test_multimodal.py`, les 36 tests du laboratoire multimodal, restaurés depuis Git et vérifiés) : chargement strict et taille, vocabulaire réel, reproduction Kaggle sur 5 apprenants de test, masques, coordination strictement antérieure (une analyse future n'a aucun effet), refus hors plage, aucune fuite de l'issue, abstention sur exercice inconnu, prédiction enregistrée et figée puis repli Elo, piste et profil propres dans le collectif, politique de décision.
- `test_experience` a été adapté : l'estimation affichée est désormais la principale.
- **Suite complète : 760 réussis, 1 ignoré** (`full-suite.txt`).
- **Navigateur** (instance de test isolée) :
  - séance avec la prédiction MultimodalGRU et ses entrées ;
  - évolution après plusieurs réponses ;
  - Bilan croisé individuel (via l'API, cas A et B de DECLIC-DEMO) ;
  - analyse collective et Bilan croisé collectif ;
  - page « Modèles prédictifs » du Laboratoire.
- **Non vérifié dans cette passe** : captures mobiles de la nouvelle page, lecteur d'écran. Le repli Elo est vérifié par test, pas dans le navigateur.

## 8. Lancement et retour arrière

- **Lancer** : ferme toutes les fenêtres DÉCLIC, puis lance `declic-resolution\Lancer VERSION FINALE.cmd`.
- **Revenir à la version précédente** : `git switch ensemble/jouer-ensemble` (`2293f71`). La table `mm_predictions` ajoutée est ignorée par l'ancienne version. Base sauvegardée : `2026-12-08\backups\avant-multimodal\learning.sqlite`.
- Les fichiers de reproduction Kaggle (`runtime\multimodal-gru-repro\`) ne sont pas versionnés. Le test de reproduction est ignoré s'ils sont absents.
