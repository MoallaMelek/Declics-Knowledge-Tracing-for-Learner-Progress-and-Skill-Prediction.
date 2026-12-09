# Jouer ensemble : analyse collective à partir du réseau de coordination

Branche `ensemble/jouer-ensemble`, partie de `4c3e3d1` (tag `avant-ensemble-4c3e3d1`). Aucun entraînement ; poids de GraphNet et d'EnhancedGRU inchangés (empreintes avant/après dans `artifacts/ensemble/`).

## 1. Le travail original, relu là où c'était utile

`decliccoordination-agent.ipynb` (62 cellules) :
- **Objectif** : aider un petit groupe de musiciens à jouer ensemble sur un tempo commun.
- **Tâche du réseau** : pour chaque note attendue d'**une piste**, prédire `écart = début joué − instant attendu`, à partir d'un extrait audio de ±600 ms. Variante audio + vidéo (énergie de mouvement), non utilisée ici.
- **Niveaux** dérivés de cet écart :
  - note bien jouée : |écart| ≤ 80 ms ;
  - musicien « bon » : au moins 80 % de notes bien jouées dans la fenêtre ;
  - équipe « synchronisée » : deux musiciens bons dont les écarts médians diffèrent de ≤ 80 ms (`TEAM_SPREAD`).
- **Données** : URMP, pistes séparées de professionnels, avec des écarts **ajoutés artificiellement** (profils pro, léger, débutant, très débutant).
- **Erreur de la métrique d'équipe** (`team_metrics`) : les fenêtres étaient appariées sur `(morceau, t0)` seulement. Deux musiciens de scénarios de perturbation différents se retrouvaient donc comparés comme s'ils avaient joué ensemble.
- **Modalité vocale** : aucune. Les instruments sont des cordes frottées, des bois et des cuivres. Pas de « Chanter ensemble ».

## 2. Ce qui est fait dans Pupitre

**Une soumission = une session.** Les pistes d'une même prise (2 à 4) et une partition commune sont envoyées ensemble.

1. **Horloge commune** (`common_expected`) : la première note du morceau, toutes parties choisies confondues, sonne à `start_s`, au même tempo pour tous. Chaque partie garde sa distance écrite aux autres, et **aucune piste n'est réalignée seule**. Un retard partagé par tous reste donc visible comme un retard sur la partition.
2. **GraphNet par piste** : le même chemin que l'analyse individuelle (`coordination_service.analyze`), avec ses contrôles (format, durée, silence, tessiture, monophonie, alignement). Une piste dont l'alignement est douteux est écartée et signalée ; s'il reste moins de deux pistes, aucune analyse collective n'est produite.
3. **Attaques communes** : des notes de parties différentes écrites à la **même position dans la partition** (même temps, en noires). Elles ne sont jamais appariées par leur rang.
4. **Contrôles de session** : toutes les pistes doivent avoir la même durée (à 1 s près), ne pas être des doublons, jouer des parties distinctes, et un profil ne peut être associé qu'à un seul musicien. La case de confirmation s'ajoute à ces contrôles sans les remplacer.

### Formules (aussi affichées dans le rapport)

| Mesure | Définition |
|---|---|
| Étendue d'une attaque | décalage max − décalage min parmi les musiciens qui la jouent |
| Écart typique entre musiciens | médiane des étendues (p90 et moyenne aussi calculés) |
| Part dans la tolérance | part des attaques communes d'étendue ≤ 80 ms |
| Décalage commun sur la partition | médiane, sur les attaques communes, de la moyenne des décalages |
| Décalage relatif d'un musicien | médiane de (son décalage − décalage médian de l'attaque) ; la médiane évite qu'un seul retardataire fasse paraître les autres en avance |
| Signalement | uniquement au-delà de 50 ms (2 × l'erreur moyenne du réseau), sur au moins 60 % des attaques |
| Duo | la relation est symétrique : on dit qui joue après l'autre, sans désigner de responsable |
| Critère d'équipe du notebook | recalculé par paire, sur cette seule session |
| Couverture | attaques communes analysées / attaques communes écrites dans la durée de l'enregistrement |
| Abstention | moins de 6 attaques communes (`LOCAL_MIN_PAIRS` du notebook) |

Aucun score sur 100.

### Bilan croisé collectif (O08)

Pour chaque musicien : les règles explicites du Bilan croisé individuel (`fusion.build`) appliquées à ses notes, plus l'observation collective s'il est décalé de façon significative par rapport aux autres. On en tire l'exercice Pupitre correspondant, avec son niveau selon les règles de maîtrise, puis :
- **avec un profil associé** : son propre historique, l'estimation Elo et l'estimation EnhancedGRU pour cet exercice, ou le motif d'abstention ;
- **sans profil** : une observation générale, sans aucun chiffre personnalisé.

Le bouton « Travailler cette compétence » n'est proposé que pour le profil actif, ou sans profil, pour qu'un exercice ne compte jamais pour quelqu'un d'autre. Ce ne sont pas GraphNet et EnhancedGRU fusionnés dans un réseau : ce sont des règles qui relient leurs sorties.

## 3. Résultats réels (URMP, 30 premières secondes)

Le réseau est comparé aux **mêmes calculs faits sur les annotations humaines** d'URMP, qui jouent le rôle de vérité de terrain pour les débuts de notes.

| Ensemble | Attaques communes | Écart typique : réseau | Écart typique : annotations | Conclusion (identique) |
|---|---:|---:|---:|---|
| Trio Hark (2 violons, alto) | 49 | 46,6 ms | 46,0 ms | « le groupe semble jouer ensemble » |
| Duo Dance (flûte, clarinette) | 43 | 20,9 ms | 17,0 ms | « le groupe semble jouer ensemble » |

- **Par piste**, l'erreur du réseau face aux annotations est de 21, 53 et 28 ms (trio) et de 23 et 35 ms (duo).
- **Limite observée** : les valeurs extrêmes sont surestimées par le réseau (p90 : 140 contre 90 ms pour le trio, 127 contre 41 ms pour le duo). Les « passages instables » qu'il désigne (mesure 1 du trio) ne sont pas confirmés par les annotations. C'est la sortie la moins fiable, et c'est écrit dans l'interface.
- **Faible part des notes dans la tolérance du trio** (environ 35 %) : l'hymne est joué avec une grande liberté de tempo (résidu de l'ajustement à tempo constant : 148 ms). Les écarts sont mesurés par rapport à une partition jouée au métronome, pas par rapport à une intention musicale.
- **Enregistrement des pistes** : à notre connaissance, URMP les a enregistrées séparément, chaque musicien suivant une vidéo de direction. Leur synchronisation reflète donc ce protocole, pas un ensemble jouant dans la même salle.

## 4. Statut

| Élément | Statut |
|---|---|
| Service collectif, persistance, isolation par profil, suppression | Implémenté, testé (11 tests ciblés) |
| Horloge commune, appariement par position, refus | Implémenté, testé avec décalages contrôlés |
| GraphNet sur de vraies pistes d'ensemble | Vérifié par inférence réelle (trio via l'interface, trio et duo via le pipeline) |
| Agrégation collective | Expérimental, non validé sur des élèves |
| Bilan croisé collectif avec Elo et EnhancedGRU | Implémenté, vérifié dans le navigateur sur des profils de test |
| Interface Partition (2 modes), formulaire, rapport, attaques, carte, cartes, historique | Implémenté, vérifié dans le navigateur (clair et sombre, mobile 375 px) |
| « Essayer avec un exemple » | Implémenté : charge de vrais fichiers URMP, l'inférence est recalculée |
| Comparaison entre tentatives collectives | Non réalisé (le numéro d'essai est enregistré) |
| Page Laboratoire dédiée | Non réalisé : cette documentation et la section « Comment c'est calculé » du rapport en tiennent lieu |
| Vidéo, chant, piano, guitare, mélange sur une seule piste | Non pris en charge (refusé ou non proposé) |

## 5. Lancement et retour arrière

- **Lancer** : `declic-resolution\Lancer VERSION FINALE.cmd`. Ferme d'abord les anciennes fenêtres DÉCLIC (instances sur les ports 8000 et 8001) pour charger le nouveau code.
- **Revenir à la version précédente** : `git switch experience/o08-learner`, qui contient `4c3e3d1` (tag `avant-ensemble-4c3e3d1`). La table `ensemble_analyses` ajoutée à la base est ignorée par l'ancienne version. Base sauvegardée avant cette mission : `2026-12-08\backups\avant-ensemble\learning.sqlite`.
