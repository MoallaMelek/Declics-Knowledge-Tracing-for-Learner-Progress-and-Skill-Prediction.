# Lancement, vérifications et limites

## Lancer
```powershell
# depuis le dossier du dépôt (branche ux/learner-redesign)
$env:PYTHONPATH='.'; python -m uvicorn axis7.server:app --port 8000
# puis ouvrir http://127.0.0.1:8000/
```
Version de secours instantanée : le commit `225c53c` (branche `academic/multimodal-validation`) reste intact et lançable tel quel.

## Vérifié (voir 17-tests-et-preuves)
- 38 tests ajoutés (`tests/test_learner_ux.py`) ; suite complète rejouée.
- 10 parcours automatisés en navigateur (nouvel utilisateur, apprenant existant, bibliothèque, reprise, changement de profil, prédictions, données insuffisantes, laboratoire, mobile, robustesse).
- Évaluation initiale de 30 questions jouée de bout en bout sur les types choix, portée, clavier, pulsation.
- Accessibilité : contraste calculé sur chaque texte visible, noms accessibles, cibles, titres, débordement horizontal, anneau de focus sur 6 pages à 320, 390, 768, 1024, 1440 et 1920 px.

## Limites connues
- Aucun lecteur d'écran (NVDA, VoiceOver) n'a été utilisé : l'accessibilité est vérifiée par calcul et par clavier, pas par écoute.
- Pas de test sur appareil tactile physique ni sur Safari/Firefox : Chromium seulement.
- `labo.html` déborde horizontalement à 390 px (page du laboratoire, hors périmètre, non modifiée).
- Le type d'exercice « Reproduire un rythme » n'a pas été joué dans l'évaluation de 30 questions (il n'en fait pas partie) ; il est couvert par la séance ciblée uniquement si présent dans les captures.
- Pas de renommage de profil (le serveur ne le propose pas) ; les profils de test sont reconnus par leur nom (heuristique).
- Les profils de démonstration utilisés pour les captures sont des copies de base de données ; la base réelle n'a jamais été écrite.
- Les captures « avant » proviennent du dossier de captures précédent (version 225c53c).
