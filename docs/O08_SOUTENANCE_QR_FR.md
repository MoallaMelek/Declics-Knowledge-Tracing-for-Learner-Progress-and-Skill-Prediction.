# Soutenance O08 — questions difficiles et réponses défendables

Simulation de jury. Réponses courtes, chiffrées, sans revendication que les artefacts ne soutiennent pas. Détails : `O08_GUIDE_PEDAGOGIQUE_FR.md`.

## A. Résultats

**1. « Votre Deep Learning perd contre la dernière valeur observée. Pourquoi le garder ? »**
Parce que l'objectif O08 est une chaîne vérifiable et honnête, pas une victoire. Sur 22 prévisions T4, la persistance fait 0,0257, le GRU-H 0,0360 ± 0,0064 sur trois graines. Le GRU reste utile comme banc prêt pour des données plus riches (coordination) et pour expliquer l'état interne ; on ne le présente pas comme meilleur.

**2. « Vous auriez pu ajuster les hyperparamètres jusqu'à gagner. »**
C'est précisément ce que nous refusons : le protocole v1 est haché (`5ac17746…`), une réplique indépendante reproduit les 792 prédictions au bit près, et les comparaisons avec la persistance sont marquées post-hoc.

**3. « Le GRU graine 44 gagne sur les 66 transitions. »**
0,0313 contre 0,0315 (arbres) et 0,0336 (persistance) : une graine, un critère secondaire non pré-déclaré, écart minuscule. Les deux autres graines font 0,0335 et 0,0440. Ce n'est pas un résultat.

**4. « Vos intervalles de confiance ? »**
Bootstrap par personne (10 000 tirages). GRU-H s42 − persistance : +0,0067 [−0,0081 ; +0,0245]. Le zéro est dans l'intervalle : pas de différence démontrée, mais aucun signe de supériorité du GRU (3/11 personnes mieux prédites).

**5. « Trois graines, c'est peu. »**
Oui ; elles mesurent l'instabilité d'optimisation, pas la généralisation à d'autres populations. On rapporte moyenne, écart-type, min et max.

**6. « Pourquoi P006 est-il si mal prédit ? »**
Le fait mesuré : son T4 reste assez proche de son T3 (persistance 0,039), alors que les modèles appris s'en écartent (arbres 0,143, GRU 0,147). Hypothèse, non testée : son niveau de PD est éloigné de celui des 8 personnes d'entraînement, et les modèles appris le ramènent vers ce niveau. Avec 11 personnes, un tel cas suffit à classer les modèles.

## B. Multimodal

**7. « Où est le résultat OMR ? »**
Il n'y en a pas : les transcriptions optiques testées sont en revue. HS utilise des métadonnées initiales lues dans le PDF, et l'interface l'écrit (« pas une sortie OMR »).

**8. « Et la coordination ? »**
Le code est raccordé et testé (90 canaux, tenseur [1, 90, 571], chargement strict, contrôle chiffré contre les décalages enregistrés par le collègue), mais les poids ne sont pas sur la machine. HC/HSC s'abstiennent ; aucune valeur inventée. Procédure : `MULTIMODAL_RUNBOOK.md`.

**9. « Votre alignement audio ↔ partition est-il validé ? »**
Non. Le diagnostic chroma/DTW affiché est une estimation pour aider la relecture humaine ; 0/88 enregistrements sont vérifiés note à note. La procédure de raccordement refuse un alignement non confirmé.

**10. « HS n'aide pas : la partition est inutile ? »**
Notre HS ne contient que 5 métadonnées redondantes avec l'identité du fragment, déjà connue de H. Le test ne dit rien d'une représentation note à note.

## C. Méthode

**11. « Pourquoi LOPO ? »** Chaque personne est testée sans que le modèle l'ait vue ; validation sur 2 autres personnes ; entraînement sur 8.

**12. « Pourquoi la MAE par personne ? »** Chaque personne pèse autant ; une personne avec plus de transitions ne domine pas.

**13. « Le Time-Aware GRU ? »** Six entraînements Yousician : −0,00004 de MAE en moyenne, signe variable selon la graine. Neutre. Violin AR n'a pas de dates, donc aucune décroissance temporelle n'y est appliquée.

**14. « Comment évitez-vous les fuites ? »** LOPO, normalisation sur l'entraînement, sélection d'époque sur la validation, historique coupé au curseur, révélation séparée, protocole haché. Testé (`tests/test_o08_leakage_audit.py`, tests e2e).

**15. « Expliquez la porte z. »** z ∈ (0, 1) par dimension : h_t = (1 − z) ⊙ n + z ⊙ h_{t−1}. z proche de 1 garde l'ancien état. Exemple réel P001, dimension 1 : z = 0,258, la mémoire se renouvelle à 74 %.

**16. « Pourquoi Softplus ? »** Le PD est une distance positive ; Softplus garantit ŷ > 0 sans couper le gradient comme ReLU.

## D. Intégrité

**17. « Qu'a fait l'IA, qu'avez-vous fait ? »** Codex a implémenté et testé la chaîne v1 ; Claude a finalisé (analyses sans réentraînement, laboratoire, gardes du raccordement, tests, documents) ; le suivi est dans `.ai/` et l'historique git. Les décisions scientifiques (protocole, cibles, refus des associations) sont tracées dans `.ai/decisions.md`.

**18. « Avez-vous modifié le modèle du collègue ? »** Non : `_coordination_original.py` conserve ses définitions ; l'adaptateur charge les poids en lecture stricte, sans entraînement.

**19. « Qu'est-ce qui changerait votre conclusion ? »** Des données de coordination réelles qui réduisent la MAE hors personne sur les 11 plis et les 3 graines, au protocole inchangé, avec un intervalle par personne qui exclut zéro.

**20. « En une phrase ? »** L'intégration fonctionne et elle est vérifiable ; le bénéfice prédictif du Deep Learning n'est pas démontré sur 11 violonistes, et nous le disons.
