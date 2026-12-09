# Version unifiée pour la validation

Référence produit : `design/product-perfection`, `913cde8`. Implémentation et vérification de l'intégration : Codex, sans sous-agent. La transmission de Claude (`docs/ux/12-TRANSMISSION-WORK.md`), la passe de perfectionnement et la passation multimodale ont été lues avant intervention. Aucune nouvelle revue par Claude n'est revendiquée.

## Démarrer

Double-cliquer sur **Lancer VERSION FINALE.cmd**. Le lanceur choisit un port libre à partir de8000, sans arrêter un programme existant, puis ouvre l'espace apprenant. Il utilise Python et les dépendances déjà installées, sans installation automatique ni entraînement.

Le lanceur existant de Claude et ses scripts restent présents. Le nouveau point d'entrée isole Python des anciens modules utilisateur qui pourraient masquer sa bibliothèque standard. Pour vérifier puis arrêter uniquement le serveur créé : `python -I scripts/launch_final.py --check`.

## Démonstration, dans la même application

1. Ouvrir le profil existant : tableau de bord, comparaison à niveau égal, progression, compétences, historique et correction illustrée. Les règles et données n'ont pas changé.
2. Ouvrir **Laboratoire**, puis **Coordination, OMR et prochain modèle**. Cliquer sur **Rejouer le contrôle réel de coordination** : six décalages sont réellement recalculés sur les secondes8–12 de *Dance*, flûte M1. Écouter l'extrait. Les résultats sont rapprochés des prédictions enregistrées par la collègue avec une tolérance de1ms.
3. Ouvrir le **Laboratoire multimodal — Violin AR** : résultats exploratoires et prévisions hors participant historiques. Le contrôle URMP est signalé séparément ; il n'ajoute aucune observation aux88 essais Violin AR.
4. Dans **Travaux scientifiques conservés**, consulter les rapports synthétiques, la décision du pilote multitâche, la confirmation indépendante F et TabM historique. Ils gardent leurs périmètres ; aucun classement commun n'est fabriqué.
5. Le Rejeu O08 conserve les modèles historiques compatibles, les reçus de prévision et la révélation après prédiction.

## Ce qui est réellement connecté

| Élément | État et limite |
|---|---|
| Pupitre | Pages apprenant, thèmes, douze exercices, notation, progression, historique, fuseaux et profils préservés. |
| O08 existant | Registre, modèles et résultats antérieurs conservés. Les prévisions restent limitées au domaine entraîné. |
| Coordination | Six poids compatibles ; sept checkpoints au total conservés octet pour octet. Contrôle réel exécutable dans le laboratoire. Sortie : avance/retard par note, pas des compétences latentes. |
| OMR | Projet original copié sans modification dans `runtime/producers/omr-original`. Adaptateur symbolique disponible. Les deux exemples optiques vérifiés restent `review_required`, avec zéro événement accepté : aucune transcription optique automatique n'est revendiquée. |
| Multimodal longitudinal | L'étude Violin AR H/HS reste disponible. HC/HSC restent bloquées sans alignements et observations de coordination validés pour cette cohorte. M1/M2 URMP ne sont pas des identités longitudinales globales. |
| Compétences et faiblesses | Les vérités terrain de compétences latentes restent synthétiques. Les résultats descriptifs des exercices Pupitre ne sont pas remplacés par ces sorties. |
| MASTER Kaggle | Aucune expérience interrompue, relancée ou modifiée par l'intégration. Aucun résultat non terminé n'est inventé. |

## Raccorder ultérieurement le modèle DL retenu

`axis7.selected_dl` accepte les familles TabM et EnhancedGRU du contrat MASTER `shared-causal-window20-binary-identities-v1`.

Après revue scientifique des résultats, extraire le ZIP MASTER puis exécuter, par exemple :

```text
python -m axis7.selected_dl CHEMIN_RESULTS --source singpad --task success --family EnhancedGRU --decision "Motif scientifique documenté après revue"
```

Cette commande n'entraîne rien. Elle exige tous les folds et les sept familles applicables de la source concernée, les signatures de protocole/environnement, les empreintes de prédictions, les poids finis et la configuration choisie sur validation. Elle peut procéder sans attendre les autres datasets. Le checkpoint représentatif est toujours **fold0, première initialisation déclarée**, et non le meilleur score test. Une sélection existante est immuable. Le registre historique n'est pas remplacé.

`POST /api/science/selected-dl/forecast` reçoit les six champs causaux bruts du prétraitement MASTER (`x`, `items`, `context`, `query`, `lengths`, `last`), applique son normaliseur enregistré et renvoie provenance, cible et admissibilité. Les cibles, champs supplémentaires, identifiants fractionnaires et valeurs dissimulées dans le padding sont refusés. Le schéma est dans `/docs` de FastAPI. Ce point d'entrée n'accepte pas des réponses Pupitre arbitraires à la place des entrées du corpus entraîné.

Une exécution technique ne prouve ni supériorité scientifique, ni transfert aux douze exercices, ni bénéfice pédagogique. L'application conserve donc l'abstention hors domaine et ne promeut jamais automatiquement un modèle grâce au test.

## Préservation et preuves

- Référence architecturale complète : `docs/references/REVISION-O08-COMPLETE.pdf` (180pages, octets d'origine) ; audit indépendant voisin. La traçabilité antérieure reste dans `docs/O08_TRACABILITE.md`.
- Résultats supplémentaires : `artifacts/science-history/` ; protocoles, prédictions et checkpoints antérieurs préservés sans entraînement.
- Coordination : `runtime/coordination/manifest.json`, `artifacts/multimodal/coordination-control-evidence.json` ; contrôle reproductible par l'API.
- Profils : comparaison des lignes de chaque table SQLite avant/après ; le profil réel conserve374 réponses. Les parcours d'acceptation utilisent une copie distincte de la fixture Claude à373 réponses, sans pollution de la base réelle.
- Les modifications visuelles sont confinées au laboratoire. Les81 autres fichiers web sont inchangés, hors éventuelle représentation LF/CRLF du checkout Git. Les règles de notation, exercices, registre servi et comparaisons longitudinales ne sont pas modifiés.

## Vérifications et limites

La suite complète a initialement donné688 succès et deux échecs du lanceur. Après correction de l'ordre des dépendances **dans l'environnement de vérification**, les deux cas ont passé, depuis le dépôt et depuis un autre répertoire. Les tests d'intégration ciblés ont également passé. La preuve donne les résultats par exécution ; il ne s'agit pas d'une nouvelle campagne scientifique.

Les dix parcours de Claude sont rejoués. Le seul ajustement de leur copie est l'acceptation du libellé réellement affiché « Choisir un profil » pour l'état sans profil sélectionné ; aucun comportement produit n'est modifié. Quatre évaluations complètes de30questions, douze exercices aux deux largeurs et dans les deux thèmes, comparaison avant/après et contrôles d'accessibilité sont conservés dans les preuves.

Sur28 paires d'écrans apprenant,27 sont identiques pixel par pixel. L'historique sombre1440 diffère sur133pixels de bord de glyphes (sur2427840pixels), sans différence de contenu ou de disposition repérée à la comparaison visuelle.

Les contrôles d'accessibilité retrouvent uniquement le petit lien inline « laboratoire » sur Aujourd'hui et Progression, déjà signalé par Claude. Pas de nouveau débordement ni problème de contraste détecté sur ces pages. Ces contrôles automatiques ne remplacent pas des tests avec un lecteur d'écran, Safari, Firefox ou un appareil tactile réel.
