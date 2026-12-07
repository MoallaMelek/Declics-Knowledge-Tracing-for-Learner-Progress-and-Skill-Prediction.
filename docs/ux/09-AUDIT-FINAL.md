# Audit de Pupitre V2 (commit 4e8ce69, étiquette `pupitre-v2`)

Relevé sur l'application lancée avec une copie de la base (profil Melek : 374 réponses, 7 jours de pratique), thème clair, 390 et 1440 px, plus les captures V2 des douze exercices et des bilans.
Hauteurs mesurées à 390 px : Aujourd'hui 3432, Pratiquer 5226, Compétences 4502, Progression 3615, Historique 3731, Profil 1716 ; laboratoire 9896 avec 92 px de débordement horizontal.

| # | Défaut observé | Page | Conséquence | Solution | Priorité | Preuve attendue |
|---|---|---|---|---|---|---|
| 1 | Quatre chiffres isolés (séances, réponses, % justes, compétences) | Aujourd'hui | L'apprenant doit interpréter seul | Les retirer ; frise « niveaux franchis + jours pratiqués » | P1 | capture, test d'exactitude |
| 2 | Deux actions concurrentes (« Ta séance » et « Prochain objectif ») | Aujourd'hui | Action principale diluée | Une action, la recommandation expliquée dessous | P1 | capture 390 |
| 3 | Grand bloc de quatre emblèmes décoratifs | Aujourd'hui | Place perdue | Emblèmes compacts, liés à une famille ou à un exercice | P1 | capture |
| 4 | Recommandation sans élément visible qui la justifie | Aujourd'hui | Raison peu comprise | Derniers essais réels au niveau proposé, provenance « règle » | P1 | test |
| 5 | Pourcentage quotidien global qui mélange les niveaux | Aujourd'hui, Progression | Fausse impression de hausse ou de baisse | Suivi par exercice et par niveau | P1 | test |
| 6 | Neuf grandes cartes identiques, même phrase répétée | Compétences | Forces et difficultés illisibles, 4502 px | Carte d'ensemble groupée, détail à la demande | P1 | hauteur, capture |
| 7 | « 100 % » chevauche la barre | Compétences 390 | Illisible | Disparaît avec la nouvelle ligne | P1 | capture 390 et 320 |
| 8 | Aucun axe du temps ; liste « Niveaux franchis » répétitive | Progression | Évolution imperceptible | Axe temporel réel, calendrier, petits multiples par exercice, périodes | P1 | capture, test |
| 9 | Cartes de 370 px avec bandeau d'emblème | Pratiquer | 5226 px, choix lent | Lignes compactes, filtres collants, statut explicite | P1 | hauteur |
| 10 | Barre pleine pour une séance interrompue à 1/1 | Historique | La barre suggère une séance réussie et complète | Un carré par question : juste, fausse, non répondue | P1 | test |
| 11 | Cartes de 220 px sans regroupement | Historique | Parcours illisible, 3731 px | Lignes compactes groupées par jour | P2 | hauteur |
| 12 | Même grand disque sur 8 exercices sur 12, grand vide dessous | Séance | Monotonie, exercices peu identifiables | Une composition par tâche, sans information sur le contenu | P1 | captures des 12 |
| 13 | Pulsation et rythme : rectangle gris peu engageant | Séance | Peu immersif, cible tactile mal identifiée | Grande surface de frappe, phases lisibles, minutages inchangés | P1 | captures, non-régression |
| 14 | Correction réduite à « La réponse était… » | Correction | L'erreur n'est pas comprise | Schéma réponse donnée / attendue à partir des données de la question (entraînement seulement) | P1 | 12 captures, tests |
| 15 | Bilan : une barre et des listes | Bilan | Peu de synthèse | Frise des tentatives, comparaison à niveau égal, prochaines étapes | P1 | capture, test |
| 16 | « le hasard donnerait environ 0 % » pour la frappe | Compétences | Formulation absurde | « pas de réussite au hasard » | P3 | capture |
| 17 | Débordement horizontal de 92 px | Laboratoire 390 | Page qui glisse | Défilement local (CSS seul) | P2 | mesure |

Décision de protocole : les corrections illustrées ne s'affichent **que pendant l'entraînement**. L'évaluation initiale et la mesure de seuil gardent le retour actuel, pour ne pas ajouter d'apprentissage au milieu d'une mesure. Aucune image affichée avant la réponse ne dépend du contenu du stimulus.
