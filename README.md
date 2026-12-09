<div align="center">

# DÉCLIC
### Pupitre — apprendre la musique à l’oreille, sans instrument

**Axe 7 · Objectif O08 — compétences de l’apprenant et performance future**

[![Validation](https://github.com/MoallaMelek/Declics-Knowledge-Tracing-for-Learner-Progress-and-Skill-Prediction./actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/MoallaMelek/Declics-Knowledge-Tracing-for-Learner-Progress-and-Skill-Prediction./actions/workflows/validate.yml)

**12 exercices sans instrument · 53 niveaux** · **MultimodalGRU intégré** · **coordination individuelle et collective** · **Laboratoire scientifique** · **thèmes clair et sombre**

[Pupitre](#pupitre-lapplication) · [Lancer](#lancer-sous-windows) · [O08](#ma-contribution-o08) · [MultimodalGRU](#multimodalgru-architecture-et-intégration) · [Coordination](#coordination-individuelle-et-collective) · [Prédire ≠ décider](#prédire-nest-pas-décider) · [Résultats](#résultats-scientifiques) · [Laboratoire](#le-laboratoire) · [Interface](#interface-liquid-glass) · [Tests](#tests-et-vérifications) · [Limites](#limites-connues-et-pistes)

</div>

<p align="center">
  <img src="docs/assets/readme/aujourdhui-light.png" width="49%" alt="Aujourd’hui, thème clair : prochaine séance, programme en pads colorés par famille d’exercices.">
  <img src="docs/assets/readme/aujourdhui-dark.png" width="49%" alt="Aujourd’hui, thème sombre : même écran.">
  <br><sub>Captures réelles de la version officielle (base de test isolée), thèmes clair et sombre.</sub>
</p>

## DÉCLIC et Pupitre

**DÉCLIC** est un projet d’ingénierie en intelligence artificielle (4ᵉ année) sur l’apprentissage musical. Il réunit
plusieurs axes de recherche ; ce dépôt porte l’**axe 7 (objectif O08)** et l’application qui les rassemble pour
l’apprenant : **Pupitre**.

- **Pupitre** est l’espace de l’apprenant : des séances courtes d’oreille musicale sans instrument (hauteur, intervalles,
  rythme, lecture, mélodies, accords…), une progression lisible, et l’analyse de son jeu sur partition, seul ou en groupe.
  Il parle le langage du musicien, pas celui du modèle.
- **Le Laboratoire** est l’espace scientifique : modèles, jeux de données, protocoles, résultats chiffrés, figures,
  intervalles de confiance et limites, avec une séparation stricte entre résultats synthétiques et historique réel.

## Pupitre, l’application

| Écran | Ce que l’apprenant y fait |
|---|---|
| **Aujourd’hui** | La prochaine action, la séance du jour expliquée exercice par exercice, ce qui tient et ce qui résiste. |
| **Pratiquer** | La bibliothèque des 12 exercices, filtrable par famille, avec l’état de chaque niveau. |
| **Séance** | Une question à la fois, correction détaillée, message du coach, bilan de fin de séance. |
| **Compétences · Progression · Historique** | Ce qui est acquis, l’évolution dans le temps, chaque séance jour par jour. |
| **Partition** | *Jouer seul* : mesurer note par note avance et retard sur un enregistrement. *Jouer ensemble* : la synchronisation d’un groupe. |
| **Profil** | Plusieurs profils sur le même poste, export des données, suppression. |

<p align="center">
  <img src="docs/assets/readme/seance-question-light.png" width="49%" alt="Question de séance, thème clair : estimation de la probabilité de réussite avant la réponse, avec ce qu’elle prend en compte.">
  <img src="docs/assets/readme/seance-question-dark.png" width="49%" alt="Même question en thème sombre.">
  <br><sub>Avant chaque réponse, une estimation expérimentale de la probabilité de réussite (masquable). Elle n’influence pas la séance.</sub>
</p>

<p align="center">
  <img src="docs/assets/readme/pratiquer-light.png" width="49%" alt="Pratiquer : recommandations et bibliothèque d’exercices avec bande de couleur par famille.">
  <img src="docs/assets/readme/competences-dark.png" width="49%" alt="Compétences en thème sombre : à renforcer, ce qui tient, pas assez de réponses.">
</p>

## Ma contribution (O08)

L’objectif O08 est l’**intelligence de l’apprenant** : estimer ses compétences, et prévoir sa performance future sans
jamais inventer un chiffre.

- **Évaluation des compétences** : règles explicites de maîtrise par exercice et par niveau (prérequis, frontière,
  maîtrise, révision espacée), une évaluation initiale, un seuil de hauteur mesuré, et l’état « pas assez de réponses »
  quand les données ne suffisent pas.
- **Prévision de la performance** : une probabilité de réussir la prochaine question, calculée et enregistrée **avant**
  la réponse (jamais recalculée après coup), puis comparée au résultat réel.
- **Modèles comparés** : formule Elo (référence transparente), EnhancedGRU (réseau historique), MultimodalGRU (réseau
  final), avec bancs d’essai synthétiques, rejeu sur historique réel, calibration et intervalles de confiance.
- **Fusion avec la coordination** : le bilan croisé relie la partition, la mesure de coordination, les essais précédents
  et l’historique Pupitre pour proposer un exercice.

## MultimodalGRU : architecture et intégration

| | |
|---|---|
| Architecture | GRU de 48 unités cachées, 23 969 paramètres ; moyenne de deux initialisations (graines 42 et 83) |
| Entrées | historique (comptes par compétence, item, difficulté), temps écoulé (jours), caractéristiques du son de la question, dernière analyse de coordination antérieure |
| Entraînement | 1 000 apprenants **simulés** (simulateur A), benchmark sur GPU Kaggle T4 ; aucune donnée réelle d’apprenant |
| Poids | `artifacts/multimodal-gru/MultimodalGRU_42/best.pt` et `MultimodalGRU_83/best.pt`, empreintes SHA-256 vérifiées au chargement |
| Dans Pupitre | prédiction principale affichée avant la réponse, avec les entrées réellement utilisées ; repli explicite sur Elo si le réseau ne peut pas répondre |

Chaque prédiction est stockée avec le nom et la version du modèle qui l’a produite ; les prédictions historiques gardent
leur modèle d’origine.

## Coordination individuelle et collective

- **Jouer seul** : un enregistrement (WAV/FLAC, une ligne mélodique) et sa partition (MusicXML ou MIDI, ou une liste de
  notes). Le réseau de coordination de l’équipe mesure, pour chaque note attendue, l’avance ou le retard en
  millisecondes ; Pupitre en tire un bilan croisé et un exercice à travailler.
- **Jouer ensemble** : une piste par musicien d’une même prise, placées sur une horloge commune ; attaques communes,
  étendue, écarts deux à deux, retard collectif, puis un bilan par musicien.
- Domaine vérifié : cordes frottées, bois et cuivres, une note à la fois. Sur un enregistrement d’élève, le résultat est
  une indication, pas une note ; il ne change ni la maîtrise, ni les séances, ni les conseils.

<p align="center">
  <img src="docs/assets/readme/partition-light.png" width="49%" alt="Partition : deux cartes, Jouer seul et Jouer ensemble.">
  <img src="docs/assets/readme/coordination-rapport-dark.png" width="49%" alt="Rapport Jouer seul en thème sombre : chiffres de synthèse, carte des décalages, bilan croisé.">
</p>

## Prédire n’est pas décider

Les **décisions** pédagogiques (quelle séance, quel niveau, quand réviser) sont prises par des **règles explicites**.
Les **prédictions** neuronales sont affichées, enregistrées et évaluées, mais **ne pilotent rien** :

> MultimodalGRU est la prédiction principale affichée, mais il ne pilote pas les décisions : sur l’historique réel
> disponible (365 réponses communes), sa perte logarithmique est 0,639 contre 0,514 pour Elo (IC 95 % de la différence
> [+0,047 ; +0,207]).

Basculer les décisions sur le réseau (`DECLIC_DECISION_ENGINE=multimodal`) est refusé tant que cette évaluation n’est pas
favorable.

## Résultats scientifiques

### Benchmark synthétique (apprenants simulés uniquement)

1 000 apprenants simulés, 22 747 tentatives de test, deux initialisations sur un découpage fixe.

| Modèle | Log-loss ↓ | AUC ↑ | ECE ↓ |
|---|---:|---:|---:|
| **MultimodalGRU** | **0,473** | **0,821** | **0,009** |
| EnhancedGRU | 0,479 | 0,815 | 0,014 |
| Contrôle ML (toutes caractéristiques) | 0,479 | 0,816 | 0,023 |
| Elo | 0,531 | 0,770 | 0,036 |

Gain de log-loss de MultimodalGRU sur Elo : **+0,058** (IC bootstrap par apprenant [+0,053 ; +0,063]) ; sur EnhancedGRU :
+0,006 [+0,005 ; +0,008]. Ces chiffres valent **dans ce monde simulé** : un seul simulateur, un seul découpage, aucune
preuve de généralisation à de vrais apprenants.

### Historique réel (un apprenant, rejeu chronologique)

| Sur les 365 réponses estimées par les deux | Log-loss ↓ | AUC ↑ | ECE ↓ |
|---|---:|---:|---:|
| **Elo** | **0,514** | **0,747** | **0,067** |
| MultimodalGRU | 0,639 | 0,603 | 0,157 |
| Taux de réussite simple | 0,592 | 0,509 | 0,067 |

**Sur données réelles, MultimodalGRU ne fait pas mieux qu’Elo** : différence de log-loss +0,125, IC 95 % [+0,047 ; +0,207],
au détriment du réseau, qui surestime certains exercices. Un seul apprenant : ces chiffres décrivent un historique, ils
ne valident aucun modèle. C’est pourquoi les décisions restent aux règles.

## Le Laboratoire

<p align="center">
  <img src="docs/assets/readme/modeles-light.png" width="49%" alt="Modèles prédictifs d’O08 : qui décide, chiffres clés, preuves synthétiques et réelles distinguées.">
  <img src="docs/assets/readme/labo-dark.png" width="49%" alt="Laboratoire en thème sombre : études récentes en cartes, état du système.">
</p>

- **Modèles prédictifs d’O08** : qui décide et qui prédit, benchmark synthétique (marqué en bleu), reproduction intégrée,
  historique réel (marqué en vert), limites, et les neuf figures exportées du benchmark, agrandissables.
- **Laboratoire** : état du système, trajet d’une prévision, bancs d’essai, contrôle réel de la coordination, glossaire
  et explication de chaque résultat, étude du temps entre les séances, archives des travaux conservés.
- Tous les noms de modèles, jeux de données (SingPAD, Yousician, URMP, Violin AR…), protocoles et limites y restent ; Pupitre
  ne les montre pas à l’apprenant.

## Interface « Liquid Glass »

Refonte complète de Pupitre et du Laboratoire, sur le système de design existant (couleurs de famille, orange d’action,
Atkinson Hyperlegible, Bodoni Moda au Laboratoire). Le **verre** est réservé à ce qui oriente et se manipule (barre
flottante, onglets mobiles, menus, dialogues, rails de filtres, barre de séance) ; le **contenu reste opaque**. Thèmes clair
et sombre de même niveau, mouvement réduit et transparence réduite respectés, flou limité aux petites surfaces.
Détails, mesures de performance et captures avant / après : [`docs/LIQUID_GLASS_REDESIGN.md`](docs/LIQUID_GLASS_REDESIGN.md).

<p align="center">
  <img src="docs/assets/readme/mobile-light.png" width="24%" alt="Aujourd’hui sur mobile, thème clair.">
  <img src="docs/assets/readme/mobile-dark.png" width="24%" alt="Aujourd’hui sur mobile, thème sombre.">
  <img src="docs/assets/readme/ensemble-light.png" width="49%" alt="Jouer ensemble : formulaire par musicien et analyses enregistrées.">
</p>

## Lancer sous Windows

**Prérequis** : Windows 10/11, Python **3.12+** avec `torch`, `fastapi`, `uvicorn`, `numpy`, `pydantic`, `pandas`,
`scikit-learn`, `scipy`, `matplotlib`, `mido`, `soundfile`, `librosa` (voir `pyproject.toml`), un navigateur récent.

```powershell
git clone https://github.com/MoallaMelek/Declics-Knowledge-Tracing-for-Learner-Progress-and-Skill-Prediction..git declic
cd declic
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]" --extra-index-url https://download.pytorch.org/whl/cpu
```

Puis double-cliquer sur **`Lancer DECLIC.cmd`** (ou `Lancer VERSION FINALE.cmd`). Le lanceur choisit le premier port libre à
partir de 8000, vérifie les modèles et ouvre Pupitre sur **Aujourd’hui**. Il n’arrête aucun autre programme. Pour utiliser
un autre interpréteur, écrire son chemin dans un fichier `.declic-python` à la racine, ou définir `DECLIC_PYTHON`.

**Données et ressources locales (jamais versionnées)**

| Ressource | Emplacement | Comment l’obtenir |
|---|---|---|
| Profils et réponses des apprenants | `runtime/learning.sqlite` (créé au premier lancement) | Local et personnel ; `DECLIC_LEARNING_DB` pointe vers une autre base, par exemple de test |
| Poids du réseau de coordination | `runtime/coordination/model/` | Fournis par l’équipe dans le paquet de transfert ; empreintes attendues dans `artifacts/multimodal/coordination-control-evidence.json`. Sans eux, l’analyse de partition s’annonce indisponible, sans rien inventer |
| Lecteur de partition de l’équipe | `runtime/producers/omr-original` (ou `DECLIC_OMR_ROOT`) | Paquet de transfert de l’équipe |
| Jeux de données bruts (SingPAD, Yousician…) | `data/music-phase4/raw/`, `data/music-phase5/raw/` | Selon leurs licences, voir `data/DATA_LICENSE.md` et `docs/DATA_PROVENANCE_AND_RIGHTS.md` |
| Secrets éventuels (`DECLIC_DEMO_SIGNING_KEY`…) | variables d’environnement ou `.env` (ignoré par git) | À définir localement ; aucun secret n’est versionné |

## Structure du dépôt

```
axis7/            serveur FastAPI, règles pédagogiques, modèles, coordination, fusion (Python)
web/              Pupitre (web/ds : système de design, pages) et Laboratoire (labo, modeles, temporal…)
artifacts/        poids publiables, résultats, rapports et figures des études
docs/             rapports, guides de soutenance, design, captures
scripts/          lanceur, préparation, construction des rapports et notebooks
tests/            tests Python, contrôles front-end en Node, scénarios navigateur (Playwright)
notebooks/        notebooks exécutés (préparation des données, entraînements)
```

**Technologies** : Python 3.12, FastAPI, PyTorch, NumPy/pandas/scikit-learn, SQLite ; front-end en JavaScript sans
framework, CSS à jetons ; Playwright pour les scénarios navigateur.

## Tests et vérifications

```powershell
.\.venv\Scripts\python -X utf8 -m pytest -q -p no:cacheprovider     # suite Python complète
npm ci; npx playwright install chromium; npm run test:browser         # scénarios navigateur (CI)
```

État de la version officielle : **760 tests Python réussis, 1 ignoré**. Empreintes SHA-256 des poids et résultats scientifiques inchangées par la
refonte ; parcours complet vérifié dans un navigateur sur une base de test isolée (séance avec estimation avant réponse,
correction, bilan, analyses individuelle et collective, Laboratoire et visionneuse de figures, thèmes clair et sombre).
La CI GitHub relance la suite Python (verte) et les scénarios Chromium à chaque envoi ; ces scénarios navigateur attendent encore l’ancienne navigation d’avant Pupitre et sont signalés en échec tant qu’ils ne sont pas mis à jour (voir les limites).

## Limites connues et pistes

- **MultimodalGRU n’a appris que sur des apprenants simulés** ; sur l’historique réel disponible (un seul apprenant), il fait
  moins bien qu’Elo. Il faut des historiques réels de plusieurs apprenants pour l’évaluer, puis le réentraîner.
- Le réseau de coordination n’a été validé que sur des enregistrements de musiciens (URMP), pas sur des prises d’élèves ;
  pas de piano, de voix ni de polyphonie ; la lecture optique d’une image de partition n’est pas disponible.
- Le bilan collectif est un calcul explicite sur les mesures, pas un modèle entraîné sur des ensembles d’élèves.
- Les scénarios navigateur Playwright (`tests/browser/`) n’ont pas été mis à jour depuis la refonte de la navigation (décembre 2026) : ils vérifient encore l’ancienne barre « Accueil · Séance · Parcours · Exercices · Laboratoire ». L’application a été vérifiée dans un navigateur par d’autres moyens ; ces scénarios restent à réécrire.
- Pistes : collecte multi-apprenants avec consentement, réentraînement et calibration sur données réelles, évaluation
  prospective des prédictions affichées, extension des instruments couverts par la coordination.

## Équipe et remerciements

DÉCLIC est un travail d’équipe. Ce dépôt intègre, sans les modifier, les contributions de mes coéquipiers :

- le **réseau de coordination audio-partition** (GraphNet) et sa validation sur URMP, utilisés en lecture seule avec
  leurs poids d’origine, pour *Jouer seul* et *Jouer ensemble* ;
- le **lecteur symbolique de partitions** (OMR) qui transforme MusicXML et MIDI en notes attendues ;
- les travaux des autres axes du projet (justesse, rythme…), décrits dans `docs/PHASE10_MODEL_AUDIT.md`.

O08 (intelligence de l’apprenant, évaluation des compétences, prédiction de la performance), l’application Pupitre, le
Laboratoire et leur intégration : Melek Moalla, avec l’assistance de Claude et de Codex pour l’implémentation, les revues et
les vérifications.

<sub>Guides pour la soutenance : `docs/O08_VALIDATION_QUICK_GUIDE.md`, `docs/O08_RAPPORT_FINAL_FR.md`,
`docs/O08_SOUTENANCE_QR_FR.md`, `docs/O08_GUIDE_PEDAGOGIQUE_FR.md`.</sub>
