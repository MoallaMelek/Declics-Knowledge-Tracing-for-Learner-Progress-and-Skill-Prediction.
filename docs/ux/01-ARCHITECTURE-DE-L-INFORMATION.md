# Architecture de l'information — espace apprenant DÉCLIC

Cinq destinations, toujours visibles (barre haute sur ordinateur, barre basse sur mobile et tablette portrait), plus le profil et le laboratoire à part.

| Destination | Route | Question à laquelle elle répond | Contenu |
|---|---|---|---|
| Aujourd'hui | `/web/aujourdhui.html` | « Que fais-je maintenant ? » | Une seule action principale selon l'état : première évaluation, reprendre, séance du jour. Évolution récente, compétences en bref, prochain objectif, activité récente. |
| Pratiquer | `/web/pratiquer.html` | « Que puis-je travailler ? » | Recommandés, catalogue des 12 exercices (recherche, catégorie, état), fiche détaillée, lancement ciblé au niveau proposé. |
| Compétences | `/web/competences.html` | « Qu'est-ce que je réussis ? » | 9 compétences lues séparément (réussite récente, repère du hasard, niveaux, erreurs récurrentes). Pas de note globale, pas de radar. |
| Progression | `/web/progression.html` | « Comment j'évolue ? » | Pratique jour par jour (deux graphiques et un tableau), niveaux franchis, première moitié contre seconde moitié par compétence, seuil de hauteur. |
| Historique | `/web/historique.html` | « Qu'ai-je fait ? » | Séances filtrables, chargées par paquets de 15, bilan ou reprise. |
| Profil (menu) | `/web/profil.html` | « Mes données » | Profil actif, changement de profil, export JSON, suppression avec saisie du nom. |
| Séance | `/web/seance.html` | — | Immersive : barre compacte (Quitter, progression, compteur), une question par écran, correction, mesure, bilan (`?bilan=ID`). |
| Laboratoire | `/web/labo.html` et vues techniques | « Comment ça marche, scientifiquement ? » | Séparé de l'apprentissage. Ce n'est pas un contrôle d'accès : aucune page n'est protégée. |

## Paramètres d'URL de la séance (inchangés ou compatibles)
`?resume=1` reprendre · `?go=1` lancer la séance du jour · `?new=1` première évaluation · `?exercise=ID&level=N` séance ciblée · `?bilan=ID` bilan d'une séance.

## Anciennes routes
`/` → Aujourd'hui (profil actif) ; `parcours.html` et `exercices.html` restent servies comme **vues techniques** avec un bandeau de retour ; `guide.html`, `labo.html`, `o08.html`, `multimodal.html`, etc. sont inchangées.

## Principe de profil
Un profil n'est pas un compte : aucun mot de passe, aucune authentification. Il sépare les progressions sur un même appareil (clé `declic-learner`). Le changement de profil invalide les requêtes en cours (compteur de génération + annulation), vide l'écran avant de recharger et se synchronise entre onglets (événement `storage`).
