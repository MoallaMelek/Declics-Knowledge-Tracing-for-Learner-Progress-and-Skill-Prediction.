# Décisions UX (courtes, justifiées)

1. **Une action principale par état sur Aujourd'hui.** Cinq états distincts (aucun profil, nouveau, reprise, données minces, régulier) ; jamais deux boutons de même poids.
2. **La séance est un espace à part.** Pas de menu pendant une question ; une barre compacte ; Quitter demande confirmation seulement si des réponses existent ; la séance interrompue reste reprenable.
3. **Correction pédagogique d'abord.** Verdict en mots et en forme (pas seulement en couleur), puis ce qui a été entendu et la bonne réponse. Les mesures (seuil de hauteur) ne sont jamais corrigées pendant leur déroulement, pour ne pas les influencer.
4. **O08 : présentation repensée, calculs identiques.** La probabilité estimée avant la réponse est toujours enregistrée avant l'affichage de l'item et jamais modifiée. Côté apprenant, elle n'apparaît que comme une note sobre (« estimation avant ta réponse ») et dans un détail optionnel ; la calibration et la comparaison à un taux simple restent dans le laboratoire. Le texte dit explicitement « modèle de référence O08 : une formule transparente, pas un réseau de neurones ». Une probabilité n'est pas une maîtrise ; une abstention n'est pas une mauvaise prédiction.
5. **Pas de note globale ni de radar.** Chaque compétence est lue séparément, avec le repère du hasard. Sous 6 réponses : « pas assez de données », jamais un pourcentage.
6. **Aucune tendance inventée.** Moins de 3 jours de pratique : on liste, on ne trace pas de courbe. Les graphiques n'ont ni lissage ni interpolation, ont des axes nommés, des infobulles et une alternative en tableau.
7. **Tutoiement partout.** Les rares textes serveur en vouvoiement sont reformulés à l'affichage uniquement ; les clés stockées ne changent pas.
8. **Palette « salle de travail calme ».** Forêt, ivoire, sauge, or ; l'ocre (jamais le rouge) pour « à travailler » ; le rouge réservé aux erreurs système. Bodoni Moda pour les titres, Atkinson Next pour le texte.
9. **Pas d'émojis, pas de cartes imbriquées, pas de gradient décoratif.** Icônes SVG dessinées pour le projet.
10. **Mouvement fonctionnel.** Courbe ease-out, moins de 320 ms, désactivé sous `prefers-reduced-motion`.
11. **Accessibilité WCAG 2.2 AA visée** : lien d'évitement, focus visible bleu distinct, cibles ≥ 24 px (44 px pour les actions principales), noms accessibles, contraste calculé, clavier complet (touches 1 à 9, clavier musical avec touches physiques).
12. **Mobile.** Barre basse à cinq entrées dès 900 px de large et moins ; feuille inférieure pour le menu profil ; clavier musical de 52 px par touche.
13. **Laboratoire séparé.** Les spécifications scientifiques des exercices (seuils, règles de mesure, références) vivent dans `exercices.html` ; la fiche apprenant ne les affiche pas.
14. **Suppression de profil** : export proposé, saisie du nom exigée, message « définitif ». Pas de renommage (non prévu côté serveur).
