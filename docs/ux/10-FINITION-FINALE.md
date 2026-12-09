# Finition finale (branche `design/final-product-refinement`, base `pupitre-v2`)

L'identité Pupitre est conservée. Les défauts traités sont ceux de `09-AUDIT-FINAL.md`.

## Ce qui change

| Zone | Changement | Défauts |
|---|---|---|
| Aujourd'hui | Une action principale avec la raison réelle de la règle de recommandation et les derniers essais à ce niveau ; courbe « niveaux franchis » sur les dates réelles et réponses par jour ; compétences groupées. Les quatre chiffres isolés et la grille « pratique récente » ont disparu. | 1 à 5 |
| Compétences | Carte d'ensemble, un seul détail ouvert à la fois | 6, 7, 16 |
| Progression | Périodes, suivi par exercice et par niveau, erreurs récurrentes, jalons | 5, 8 |
| Pratiquer, Historique | Lignes compactes, filtres, séances groupées par jour, un carré par question | 9 à 11 |
| Séance | Composition fixe par tâche d'écoute, grande zone de frappe | 12, 13 |
| Correction, bilan | Schéma réponse donnée / attendue (entraînement seulement), frise des réponses, comparaison au même niveau | 14, 15 |
| Laboratoire | Débordement à 390 px corrigé (CSS seul) | 17 |

Serveur : un seul ajout, en lecture seule, `GET /api/learn/learners/{id}/timeline`. Aucune question, aucun stimulus, aucune règle de correction, aucun seuil, aucun minutage, aucun événement enregistré, aucun modèle n'est modifié.

### Ce qui est visible pendant l'évaluation (à signaler au protocole)

Deux changements de présentation s'appliquent aussi à l'évaluation initiale :

- le schéma de structure de la tâche (par exemple « 1er son / 2e son ») : il est identique pour chaque question du même type, fixe, et ne dépend ni du contenu ni du déroulement du son ;
- la zone de frappe agrandie, avec des anneaux immobiles et sans compteur.

Ils ne donnent pas d'indice sur la réponse. Leur neutralité est argumentée par construction, pas démontrée par une étude avec des participants. Les corrections illustrées ne s'affichent ni en évaluation ni pendant la mesure de seuil (`tests/test_review_contract.py`).

## Avant / après (mêmes données, mêmes tailles, Chromium)

Hauteur de page à 390 px, profil à historique long (374 réponses) :

| Page | Pupitre V2 | Final |
|---|---|---|
| Aujourd'hui | 3432 | 3070 |
| Pratiquer | 5226 | 3139 |
| Compétences | 4502 | 1509 |
| Progression | 3594 | 3661 |
| Historique | 3731 | 2193 |
| Laboratoire (débordement horizontal) | 92 px | 0 px |

La page Progression est légèrement plus longue : elle montre davantage d'information. La longueur n'est pas à elle seule une mesure de qualité, et aucun test utilisateur n'a été mené.

Les exercices comparés reprennent les mêmes types et niveaux, mais les stimuli sont tirés au hasard à chaque lancement.

## Vérifications

- Suite complète : 674 réussis, 1 ignoré (référence avant : 665 et 1).
- 10 parcours automatisés : 10 réussis.
- Évaluation de 30 questions jouée quatre fois (clair et sombre, 1440 et 390) : 30/30 enregistrées, aucun débordement, aucune erreur de console.
- 7 pages à 320, 390, 768, 1024, 1440 et 1920 px, deux thèmes : aucun débordement horizontal, aucune erreur de console.
- Contrôles automatiques de contraste, noms accessibles, cibles, identifiants et niveaux de titres. Reste signalé : le lien « laboratoire » inséré dans une phrase (67 × 18 px), cas prévu par l'exception WCAG des liens en ligne.

## Lancer

```powershell
cd C:\Users\moall\Documents\Codex\2026-12-07\declic-ux-redesign
$env:PYTHONPATH='.'; & C:\Users\moall\Documents\Codex\2026-12-06\new-chat\implementation\.venv\Scripts\python.exe -m uvicorn axis7.server:app --host 127.0.0.1 --port 8000
```

Puis ouvrir http://127.0.0.1:8000/. La variable `DECLIC_LEARNING_DB` permet de viser une copie de la base. Retour à la version précédente : étiquette `pupitre-v2`.

## Limites

- Aucun lecteur d'écran, aucun appareil tactile physique, ni Safari ni Firefox : Chromium seulement.
- L'audio n'a pas été écouté : les tests pilotent l'interface.
- Le résumé serveur `newly_mastered` compare avec tout l'historique : un ancien bilan peut annoncer un niveau franchi plus tard. L'interface filtre sur la durée de la séance ; le serveur n'est pas modifié.
- Quand le nombre de frappes diffère du rythme demandé, la correction ne montre que le rythme attendu.
- Sorties O08 : les emplacements existants sont conservés ; aucune intégration nouvelle ni simulée. La formule O08 et Elo ne sont pas des réseaux de neurones.
- La séparation apprenant / laboratoire n'est pas un contrôle d'accès.
