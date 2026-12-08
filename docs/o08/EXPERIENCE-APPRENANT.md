# DÉCLIC · Expérience apprenant O08 : résumé, preuves, limites

Branche `experience/o08-learner`, partie de `bb1d8b5` (tag `avant-experience-bb1d8b5`). Aucun entraînement, aucun benchmark, aucun nouveau dataset. Aucun push.

## 1. Résumé exécutif

- **Avant chaque question compatible**, Pupitre affiche « Chance estimée de réussite : NN % ». Le chiffre est la **moyenne des cinq EnhancedGRU** (`declic-gru-a1x5`), calculée côté serveur à la création de la question, à partir des seules réponses antérieures, et **enregistrée une fois** (`dl_predictions`, clé = identifiant de la question). Un rechargement relit la même valeur (vérifié : 90/90 dans les scénarios, et dans le navigateur).
- **Abstention en mots, jamais en chiffre** : « Ton profil d'apprentissage se construit. » (moins de 5 réponses, avec le nombre restant), « Estimation indisponible pour cet exercice. » (question hors vocabulaire commun des cinq modèles), « Estimation momentanément indisponible. » (modèle absent ou en erreur).
- **Étiquette visible** « Réseau expérimental » et bouton **Masquer / Afficher l'estimation** (préférence locale du navigateur).
- **Exposition enregistrée** : colonne `dl_predictions.shown_before` = 1 si l'estimation était visible au moment de répondre, 0 sinon (masquée, abstention, premier bilan, mesure de seuil). Le serveur refuse d'enregistrer « vu » si l'estimation n'existait pas. Les futures évaluations pourront séparer observations exposées et non exposées.
- **Jamais pendant le premier bilan ni pendant la mesure de seuil** : ces mesures restent sans ajout pouvant les influencer (règle déjà en place dans Pupitre).
- **Après la réponse**, le long paragraphe technique est remplacé par un **message personnel local** (`axis7/coaching.py`, version `declic-coach-v1`) qui rappelle la vraie estimation, uniquement si elle était affichée, puis la correction illustrée existante, inchangée. Un lien discret mène aux détails scientifiques dans Progression.
- **Elo (`declic-elo-v1`) reste le moteur des décisions** (séances, difficulté, conseils) et reste enregistré à côté de chaque prédiction.
- **Navigation** : nouvel onglet « Partition » (bureau et mobile) vers l'espace existant « Jouer avec la partition » : import MusicXML/MIDI par le lecteur symbolique de la contribution OMR, analyse GraphNet du collègue, historique des essais, Bilan croisé.

## 2. Personnalisation dynamique : ce qui est vrai

Boucle réelle : historique lu en base → estimation → affichage → réponse → enregistrement → la question suivante relit l'historique mis à jour. **Les poids ne changent pas** (empreintes identiques avant et après, `integrite-modeles.txt`). Ce n'est pas un réentraînement en ligne.

Vérifié par test (`tests/test_experience.py::test_new_answers_really_enter_the_next_forecast`) : la probabilité enregistrée est **exactement** la sortie du réseau recalculée sur l'historique à jour (écart < 1e-9), et `history_n` augmente d'une unité par réponse.

## 3. Scénarios contrôlés (base temporaire, jamais la vraie)

`predictions-scenarios.csv` (90 lignes) et `scenarios-summary.json`. Intervalles niveau 1 sauf mention.

| Scénario | 1re estimation | Dernière | Elo à la fin |
|---|---:|---:|---:|
| 14 réussites de suite | 85,1 % | 85,9 % | voir CSV |
| 14 échecs de suite | 79,7 % | 77,1 % | 27,3 % |
| Historique mixte | 83,1 % | 82,1 % | voir CSV |
| Rythmes niveau 1 | 50,7 % | 45,6 % | voir CSV |
| Intervalles niveau 2 | 60,6 % | 59,8 % | voir CSV |

Jumeaux (mêmes 6 premières réponses, puis 6 réponses opposées) : écart croissant 0,0 → 0,9 → 1,7 → 2,4 → 2,9 → **3,4 points**.

**Limite honnête et importante** : le réseau réagit bien aux réponses (sens correct, effet cumulatif), mais **très faiblement**. Il est surtout guidé par l'exercice et le niveau. Après 9 échecs consécutifs, il estime encore 78 %, alors qu'Elo descend à 30 %. C'est cohérent avec ce qu'on savait déjà : réseau entraîné sur des apprenants simulés, log-loss 0,593 contre 0,505 pour Elo sur l'historique réel d'un apprenant. Le message après la réponse le dit dans ce cas : « L'estimation (78 %) n'a pas encore suivi tes dernières réponses : cet exercice te résiste en ce moment. »

## 4. Logique des messages (`axis7/coaching.py`)

- Phrase principale = résultat × bande de l'estimation affichée (≥ 70 %, 40–70 %, < 40 %), 2 à 3 variantes chacune ; sans estimation affichée, phrase sans chiffre.
- Cas spécial : estimation haute + au moins 3 erreurs de suite sur l'exercice → la phrase dit que l'estimation n'a pas suivi.
- Seconde phrase factuelle : première question de ce type, retour à la réussite après une erreur, série d'au moins 3 réussites ou erreurs, erreurs fréquentes (≥ 3 sur les 6 dernières).
- Jamais « progrès » sur une seule réussite ; jamais de mot qui fasse d'une erreur du modèle une faiblesse de l'élève (vérifié par test sur toutes les variantes).
- Variante choisie par empreinte de l'identifiant de question : déterministe, sans hasard, identique après rechargement. Le message est stocké avec le résultat.

## 5. Tests

- Nouveaux : `tests/test_experience.py` (5 tests : estimation avec la question et figée, abstentions en mots, exposition enregistrée et message cohérent, nouvelles réponses présentes dans l'inférence suivante, règles des messages).
- Ciblés : 151 réussis (expérience, réseau ombre, boucle apprenant, UX apprenant).
- Suite complète : voir `full-suite.xml` et le résumé ci-dessous.

## 6. Parcours navigateur réel (instance de test, port 8010, base temporaire)

Captures dans `captures/` : estimation avant la question (84 %), même valeur après rechargement, retour après erreur rappelant 84 %, estimation masquée puis retour sans chiffre, accueil en thème clair avec l'onglet Partition, espace Partition sur mobile, barre mobile à 6 onglets sur une ligne après correctif (largeur 375 px, aucun débordement mesuré).

Non fait : test au lecteur d'écran, écoute du son pendant ce parcours, test sur un autre PC.

## 7. Ce qui n'a pas été fait (hors périmètre ou volontairement reporté)

- Espace Partition dédié avec visualisation de la partition et caractéristiques musicales : non créé. L'onglet mène à l'espace existant qui importe et lit la partition. **REPORTÉ**.
- OMR optique : toujours bloquée par le décodeur ; seule la lecture symbolique MusicXML/MIDI fonctionne. **BLOQUÉ TECHNIQUEMENT** (inchangé).
- Réorganisation de Progression en espace O08 complet : non faite ; la section existante « Les deux estimations faites avant tes réponses » reste la vue scientifique. **REPORTÉ**.
- Fusion neuronale coordination → EnhancedGRU : **BLOQUÉ PAR LES DONNÉES** (inchangé).

## 8. Verdict

P0 atteint et vérifié : prédiction neuronale réelle, visible avant la réponse, figée, exposition tracée, historique réellement pris en compte, message contextualisé local. P1 partiel : accès direct à l'espace Partition/Coordination/Bilan croisé depuis la navigation. La principale réserve est scientifique, pas technique : le réseau mis en avant est peu sensible à l'historique et moins bon qu'Elo sur le seul apprenant réel. C'est pour cela qu'Elo garde les décisions.

## 9. Lancement

`C:\Users\moall\Documents\Codex\2026-12-08\declic-resolution\Lancer VERSION FINALE.cmd` (premier port libre à partir de 8000). Si une ancienne instance tourne encore sur 8000, la nouvelle prendra 8001 : utiliser l'adresse affichée. Secours : `implementation\declic-final\Lancer VERSION FINALE.cmd`. Base réelle sauvegardée avant modification : `2026-12-08\backups\avant-experience\learning.sqlite`.
