# Matrice de traçabilité : code ↔ révision Claude (180 pages) ↔ constats d'audit F01–F21

Sources : `deep-research/references/O08-tracabilite.csv` (lignes T01–T18, sections de la révision) et `O08-exhaustive-audit.md` (F01–F21). État au 7 décembre 2026. « Testé » renvoie à un test exécuté dans la régression finale.

## 1. Recommandations de la révision (T01–T18)

| Id | Recommandation (révision) | Constats | Implémentation | Preuve | État |
|---|---|---|---|---|---|
| T01 | Séparer observation, résultat, état, prévision | F06, F07 | `contracts.py` (`Observation`, `Reference`), 3 sorties distinctes dans `api.py` | `test_multimodal.py`, e2e « outcome revealed separately » | Fait, testé |
| T02 | Opportunités et absences | F01, F07 | `fusion.fuse_attempt` : E attendus, `missing` vs `confirmed_omission`, bornes | `test_multimodal.py` (fusion) | Fait, testé sur fixtures ; pas de données réelles |
| T03 | Tolérance temporelle versionnée | F05 | 80 ms dans `fusion.py` ; `quarter_to_seconds` exige un tempo vérifié | tests de contrats | Fait, testé |
| T04 | Erreur de référence et calibration séparées | F06 | `kind` optical/symbolic/reviewed ; optique refusée si non acceptée | `test_multimodal.py` (OMR) | Fait ; calibration du détecteur non traitée |
| T05 | Identités et événements musicaux | F14 | `Event` (event_id, part_id), clés d'essai `P001_T1_3D_F1`, SHA-256 des fichiers | e2e « associations update together » | Fait, testé |
| T06 | Révisions, unicité | F09, F04 | `reference_revision` vérifiée dans le raccordement ; dédoublonnage et conflit dans la fusion | `test_multimodal_finalisation.py` | Fait partiellement (pas de ledger, volontairement) |
| T07 | Disponibilité avant la prévision | F11 | Historique coupé au curseur ; contexte du prochain essai limité au fragment | e2e « history cutoff » ; `test_o08_leakage_audit.py` | Fait, testé |
| T08 | Éligibilité par domaine et cible | F02, F13, F19 | Modèles multimodaux séparés des modèles O08 historiques ; statut et abstention | `test_multimodal_api.py` | Fait, testé |
| T09 | Fusion de preuves sans fusion apprise | F06, F16 | `MultimodalGRU` sur le patron EnhancedGRU ; aucun réseau audiovisuel nouveau | `models.py`, tests | Fait |
| T10 | Admission selon capacité réelle | F13, F16 | `producer_states` dynamiques ; chargement strict + contrôle chiffré | `test_multimodal_finalisation.py` (états, connect) | Fait, testé ; poids réels absents |
| T11 | Technique, posture, qualité | F13, F16 | Aucune revendication | — | Reporté (conforme à la décision « différer ») |
| T12 | Comparaison à information égale | F19 | Conditions H/HS/HC/HSC au même protocole ; étude temporelle à paramètres égaux (12 781) | `temporal-consistency.json` | Fait pour H/HS et temporel ; HC/HSC bloqués |
| T13 | Tranche démontrable limitée | F01, F05, F07, F14 | Laboratoire `web/multimodal.html` | 9 + 14 contrôles navigateur | Fait, testé |
| T14 | Métriques, validation distincte, pré-enregistrement | F08, F11 | LOPO, validation séparée, protocole haché, réplique r1 bit à bit, post-hoc étiqueté | `test_multimodal_finalisation.py` | Fait, testé |
| T15 | Monolithe, contrats, traçabilité | F18 | Dépôt unique, modules `axis7/multimodal/*` | ce document | Fait |
| T16 | Benchmark et pilote | F17, F19 | Banc v1 ; pilote réel non conduit | — | Partiel (protocole oui, étude réelle non) |
| T17 | Dépendances et remise locale | — | Runbook, manifestes, paquet git | `ARTIFACT_MANIFEST.json`, `delivery/` | Fait |
| T18 | Bayésien, temporel avancé | F12 | Non importé ; seule l'étude `past_gaps` à paramètres égaux | — | Reporté (conforme) |

## 2. Constats d'audit (F01–F21)

| F | Constat (résumé) | Traitement dans cette implémentation | État |
|---|---|---|---|
| F01 | Opportunités attendues imprécises | E = événements non-silence de la référence ; bornes | Traité (T02) |
| F02 | Éligibilité non appliquée | Abstention HC/HSC ; statut par prévision | Traité pour O08 multimodal |
| F03 | Retrait de modèle non démontré | Hors périmètre multimodal | Non traité ici |
| F04 | Soumission partiellement validée | Raccordement : aucun dataset partiel, pointeur atomique | Traité pour le raccordement |
| F05 | Contexte de conversion des ms | Tempo vérifié exigé | Traité |
| F06 | Calibration du détecteur non intégrée | Séparation référence/observation ; calibration non faite | Partiel |
| F07 | Note manquée affirmée comme échec | `missing` ≠ `confirmed_omission` | Traité |
| F08 | Incertitude de probabilité vs prévision | Bootstrap par personne, intervalles affichés | Traité pour les comparaisons |
| F09 | Unicité des révisions | Révision de référence contrôlée | Partiel |
| F10 | Rejeu renvoyant la réponse stockée | Trace du GRU recalculée sur le checkpoint, égale à `nn.GRUCell` | Traité pour le laboratoire |
| F11 | Données de test non exclues | LOPO + coupure d'historique | Traité, testé |
| F12 | Postérieur temporel après longue pause | Moteur bayésien non repris | Non applicable (reporté) |
| F13 | Admission des producteurs | Hash, chargement strict, contrôle, provenance `real` | Traité, testé |
| F14 | Ambiguïté surévaluée | Alignement DTW étiqueté non validé ; confirmation exigée | Traité |
| F15 | Exemples numériques incomplets | Guide pédagogique : exemples chiffrés réels | Traité (documentation) |
| F16 | Contrats candidats incomplets | Contrats OMR et coordination ; autres contributions non | Partiel |
| F17 | Détails d'expérience manquants | Protocole v1 + runbook | Traité pour O08 |
| F18 | Feuille de route incohérente | Hors code | Non traité ici |
| F19 | Changement de cible de l'incumbent | Modèles multimodaux séparés ; historiques intacts | Traité |
| F20 | Politique de retrait des exports | Hors périmètre | Non traité |
| F21 | Couverture surévaluée | Ce tableau sépare « fait », « partiel », « non traité » | Traité |
