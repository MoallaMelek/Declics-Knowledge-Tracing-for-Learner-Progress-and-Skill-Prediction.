# Diagnostic : l'estimation EnhancedGRU bouge à peine (87 → 88 → 89 %)

Vérifié le 9 décembre 2026 sur une **copie** de la vraie base (profil « Melek », 397 réponses), par `scripts/diagnose_gru_history.py`. Aucun réentraînement, aucune modification des probabilités.

## Verdict : ni un bug ni un problème d'arrondi, une limitation du modèle

**1. Pas un bug.** Sur les 16 dernières questions, la probabilité enregistrée est **identique** (écart < 1e-9) à celle recalculée avec l'historique qui existait au moment de la question. L'historique transmis augmente d'une réponse à chaque question (381, 382, …, 396). Chaque nouvelle réponse entre donc bien dans l'inférence suivante.

**2. L'arrondi n'explique qu'une partie de l'impression.** Valeurs brutes sur la série d'intervalles (niveau 1) : 0,8964 → 0,8959 → 0,8955 → 0,8989 → 0,8976 → 0,9004. Elles bougent de 0,1 à 0,3 point, presque toujours dans le bon sens (montée après une réussite, baisse après une erreur), mais l'affichage arrondi reste à 90 %. L'arrondi masque des variations réelles, très petites.

**3. La cause : un modèle peu sensible aux réponses récentes quand l'historique est long.**
- Ablation sur l'historique de la dernière question (396 réponses) : passer les **10 dernières** réponses toutes en juste ou toutes en faux ne fait varier p que de **+0,6 / −0,4 point**. Le réseau utilise pourtant l'historique : toute l'histoire juste donne 98,8 %, toute l'histoire fausse 68,7 %. Avec seulement les 5 dernières réponses, p = 72,5 %.
- Interprétation (hypothèse cohérente avec les chiffres, non démontrée formellement) : l'encodage du réseau inclut des cumuls sur tout l'historique. Après près de 400 réponses, quelques réponses de plus pèsent très peu. Le réseau a été entraîné sur des apprenants **simulés**, 133 en entraînement, aux historiques sans doute plus courts que le tien.
- Le réseau ne voit que « exercice@niveau » : il **ne sait pas quel intervalle** est posé. Toutes les questions d'intervalles niveau 1 sont pour lui la même question. La difficulté propre à chaque question est invisible pour lui.

**4. Conséquence : sur cet exercice, le réseau est mal calibré pour toi.** Ton taux réel aux intervalles niveau 1 est **5/19 (26 %)**. Elo estimait 31 à 35 %, le réseau 90 %. Le réseau s'appuie surtout sur ton taux global (285/397 = 72 %) et sur ce que les apprenants simulés réussissaient à ce niveau. C'est cohérent avec la mesure déjà connue sur ton historique : log-loss 0,593 pour le réseau contre 0,505 pour Elo.

## Ce qu'il faut dire au jury

« L'estimation affichée est la vraie sortie du réseau, recalculée à chaque question avec tout l'historique. Elle bouge peu parce que le réseau, entraîné sur des apprenants simulés, s'appuie surtout sur le taux de réussite global et ne voit pas la question exacte. Sur mon propre historique, il surestime nettement mes résultats aux intervalles, alors qu'Elo suit mieux. C'est pour cela qu'Elo décide, et que le réseau reste expérimental et enregistré pour une future validation sur de vrais élèves. »

## Ce qui n'a pas été fait

Aucune correction du modèle (pas d'entraînement), aucun lissage ni ajustement des pourcentages. Une piste future, qui demanderait un réentraînement : des caractéristiques par compétence et une fenêtre récente, et des historiques d'entraînement aussi longs que ceux des vrais utilisateurs.
