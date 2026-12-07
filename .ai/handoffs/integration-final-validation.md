# Intégration finale — reprise durable

Objectif : une seule application depuis913cde8, sans perte du produit Claude, des profils ou des résultats scientifiques. Auteur, relecteur de code et vérificateur de cette intégration : Codex ; pas de revue indépendante supplémentaire ni de sous-agent.

Décisions : enrichir le laboratoire existant ; contrôle URMP réellement exécuté mais non attribué à Violin AR ou Pupitre ; OMR optique en revue ; nouveau registre DL explicite et indépendant du registre historique ; aucune promotion automatique, sélection de configuration sur validation et représentant fold0/init fixe. Aucun entraînement ni changement du benchmark Kaggle.

Fichiers : `axis7/scientific_integration.py`, `axis7/selected_dl.py`, API multimodale et serveur, bloc limité de `web/labo.*`, état de cohorte dans `web/multimodal.js`, lanceur Python et CMD. Les pages et règles Pupitre sont préservées.

Tests : suite complète688réussis/2échecs d'environnement ; les2échecs ont passé en reprise après correction d'un `typing.py` utilisateur masquant la bibliothèque standard.42contrôles ciblés passés. Dix parcours, quatre évaluations30/30 et douze exercices clair/sombre aux deux largeurs rejoués. Les nouveaux contrôles archive et la dernière révision sont vérifiés avant clôture dans le journal final.

Limites : absence de véritables historiques d'apprenants appariés avec URMP ; aucune supériorité ou compétence latente réelle déduite de la seule inférence ; modèle Kaggle à choisir après revue ; défaut d'accessibilité préexistant du lien inline conservé et documenté.

Exploitation : `Lancer VERSION FINALE.cmd` ; `docs/INTEGRATION_FINALE.md`. L'arbre UX de Claude et les worktrees scientifiques sont intacts. Aucun push ni déploiement.
