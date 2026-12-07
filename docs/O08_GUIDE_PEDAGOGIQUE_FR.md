# Guide pédagogique O08 — comprendre et défendre chaque choix

Guide de préparation à la validation du 9 décembre 2026. Chaque notion suit le même plan : **intuition → explication technique → formule → exemple chiffré → exemple du projet → fichiers → questions du professeur → réponses défendables**. Tous les chiffres viennent des artefacts sauvegardés (`artifacts/multimodal/violin-ar-20261207-v1`, `artifacts/multimodal/finalisation-20261207`, `artifacts/multimodal/temporal-verification.json`). Aucun n'a été arrondi en faveur du Deep Learning.

---

## 1. O08 et ses trois sorties

**Intuition.** O08 répond à : « que va probablement faire cet apprenant au prochain essai, et sur quelle base ? ». Il ne note pas l'élève ; il prévoit une mesure future à partir de mesures passées.

**Technique.** Trois sorties distinctes, jamais fusionnées en un score unique :
1. **Prévision** du PD au prochain essai (nombre positif, unités PD), avec son statut (`exploratory_out_of_participant_prediction`) ou une **abstention** motivée.
2. **Profil descriptif** : dernier PD, pente, couverture, dSI. Il décrit, il ne mesure pas une compétence (`skill_estimate.status = descriptive_only`).
3. **Provenance** : personnes d'entraînement, de validation, checkpoint (SHA-256), protocole (SHA-256), données réellement utilisées.

**Exemple du projet.** P001, condition 3D, après 3 essais : prévision GRU-H graine 42 = 0,1223 ; entraîné sur P004–P011, validé sur P002–P003, époque retenue 19, checkpoint `da111e62…`.

**Fichiers.** `axis7/multimodal/api.py` (route `/learner/{id}`), `axis7/multimodal/longitudinal.py`.

**Questions / réponses.**
* *« Pourquoi pas une note de maîtrise ? »* — Le PD mesure la ressemblance du geste avec un avatar expert. Aucune donnée ne relie PD et maîtrise musicale générale ; afficher une « compétence » serait une affirmation non validée.
* *« Pourquoi garder l'abstention ? »* — Une valeur de substitution (par exemple remplacer la coordination absente par 0) produirait une prévision qui a l'air réelle mais qui ne repose sur rien.

## 2. Knowledge Tracing (KT)

**Intuition.** Suivre l'état d'un apprenant au fil des tentatives pour prévoir la suivante.

**Technique.** Le KT classique (BKT, DKT) prévoit la probabilité de réussir un item binaire. Ici la cible est **continue** (PD) : c'est du KT au sens large, une régression séquentielle sur l'historique d'une personne. L'état caché du GRU joue le rôle de « l'état de connaissance » latent, mais ses 12 dimensions ne sont pas des compétences nommées.

**Formule.** ŷ_{t+1} = f(x_1, …, x_t, contexte_{t+1}).

**Question.** *« C'est vraiment du Knowledge Tracing ? »* — C'est du traçage longitudinal de performance avec la même structure (historique → état → prévision). Nous disons explicitement que la cible n'est pas une probabilité de maîtrise.

## 3. Les quatre jeux de données

| Jeu | Ce qu'il apporte | Utilisation dans O08 | Interdit |
|---|---|---|---|
| **Violin AR** | 11 violonistes, 88 essais, 22 séquences de 4 essais, audio, PDF, PD/dSI | Banc principal multimodal (v1) | Inventer des dates : seul l'ordre T1–T4 est connu |
| **Yousician** | Grand historique horodaté | Étude temporelle (Time-Aware GRU), Phase 7 | Mélanger ses apprenants avec Violin AR |
| **SingPAD** | Chant, évaluations | Résultats historiques conservés séparément | Le joindre à Violin AR |
| **AMME** | Données musicales d'expérience | Idem, domaine séparé | Idem |

**Question.** *« Pourquoi ne pas tout fusionner pour avoir plus de données ? »* — Les cibles, les personnes et les instruments diffèrent ; aucune clé ne relie ces personnes. Toute jointure serait une association inventée (règle `MODEL_ELIGIBILITY_POLICY.md`).

## 4. Cible, entrées, sorties, dimensions

**Cible.** PD futur = médiane des PD finis sur les régions d'intérêt (ROI) gestuelles de l'essai suivant. 62 ROI ont un PD invalide ; la médiane ne retient que les valeurs finies, et la couverture est conservée comme variable.

**Entrées par essai passé (H, 5 valeurs)** : PD, dSI, couverture du PD, rang de l'essai / 4, variation de PD.
**Contexte du prochain essai (H, 6 valeurs)** : rang du prochain essai / 4, indicateur 3D, one-hot du fragment F1–F4.
**HS** ajoute 5 valeurs de partition : numérateur et dénominateur de la mesure initiale, armure en quintes, rang de la partie, nombre de pages du PDF.
**HC / HSC** ajoutent 5 valeurs de coordination par essai passé (médiane signée, médiane absolue, MAD en ms, fraction dans la tolérance, indicateur de présence) → historique de dimension 10.

**Dimensions du GRU.** Entrée 5 (H/HS) ou 10 (HC/HSC), état caché 12, embedding du fragment 3, tête 12+contexte+3 → 12 → 1. Les modèles sont volontairement petits : 8 personnes d'entraînement seulement.

**Exemple chiffré.** P001 3D F1 : PD T1 = 0,1355, T2 = 0,1255, T3 = 0,1208. Variation T2→T3 = −0,0047.

## 5. Adaptateur OMR (partition)

**Intuition.** Transformer une partition en événements attendus (hauteur, instant musical) que l'on peut comparer à une performance.

**Technique.** `omr_adapter.import_reference` importe un MusicXML/MIDI ; `adapt_optical` accepte une sortie optique **seulement** si elle est marquée acceptée. Le contrat `Reference` porte `kind` (symbolic | optical | reviewed), une révision (hash) et la carte de tempo. `quarter_to_seconds` refuse de convertir sans tempo vérifié depuis la noire 0.

**Exemple du projet.** Les transcriptions optiques testées sont restées en `review_required` ; les 4 références disponibles sont des métadonnées lues dans le PDF (mesure, armure, rang, pages). Le laboratoire affiche donc « pas une sortie OMR ».

**Fichiers.** `axis7/multimodal/omr_adapter.py`, `contracts.py`, `scripts/render_score_previews.py` (aperçu PNG du PDF original, vérifié par SHA-256).

**Question.** *« Avez-vous un résultat OMR ? »* — Non. Le connecteur est prêt et testé sur fixtures ; aucune transcription optique des fragments n'a été acceptée. HS n'utilise que le contexte initial de notation.

## 6. Adaptateur coordination et les 90 canaux

**Intuition.** Le modèle du collègue écoute 4 secondes d'audio et, pour chaque note attendue, estime le décalage en millisecondes entre la note jouée et la note prévue.

**Technique.** Tenseur `[1, 90, 571]` : 64 bandes mel + 1 flux spectral positif + 12 chroma + 12 classes de hauteur attendues + 1 canal d'attaque attendue = **90 canaux** ; 401 trames (4 s, hop 160 à 16 kHz) + 85 trames de contexte de chaque côté = 571. Sortie du réseau × 100 → ms. Chargement `weights_only`, `strict`.

**Formule.** trames = 4 000 ms / 10 ms + 1 = 401 ; 401 + 2 × 85 = 571.

**Fichiers.** `axis7/multimodal/coordination_adapter.py`, `_coordination_original.py` (définitions originales préservées), `scripts/connect_coordination.py`.

**Question.** *« Pourquoi HC et HSC n'ont pas de résultat ? »* — Les poids du collègue ne sont pas sur la machine. La chaîne est prête et testée avec un prédicteur synthétique **étiqueté synthétique**, que la procédure refuse d'utiliser pour le dataset réel (`observation_not_real`).

## 7. Fusion des observations

**Technique.** `fusion.fuse_attempt` compte les événements attendus E (hors silences), supprime les doublons identiques, rejette les contradictions, distingue `missing` (non observé) et `confirmed_omission` (absence confirmée). Elle renvoie des **bornes** de réussite plutôt qu'un chiffre unique.

**Formule.** borne basse = bons / E ; borne haute = (bons + manquants) / E ; « bon » = |décalage| ≤ 80 ms.

**Exemple chiffré.** E = 10, 6 bons, 2 manquants, 2 hors tolérance → [0,6 ; 0,8].

**Question.** *« Pourquoi des bornes ? »* — Une note non détectée n'est pas une erreur prouvée de l'élève ; elle peut venir du détecteur (constat d'audit F07).

## 8. GRU et ses portes

**Intuition.** Une mémoire qui décide, à chaque essai, ce qu'elle oublie (z) et quelle part du passé elle utilise pour proposer du nouveau (r).

**Formules (identiques à `torch.nn.GRUCell`).**
* r = σ(W_ir x_t + b_ir + W_hr h_{t−1} + b_hr)
* z = σ(W_iz x_t + b_iz + W_hz h_{t−1} + b_hz)
* n = tanh(W_in x_t + b_in + r ⊙ (W_hn h_{t−1} + b_hn))
* h_t = (1 − z) ⊙ n + z ⊙ h_{t−1}

**Exemple chiffré (une dimension).** h_{t−1} = 0,5, z = 0,25, n = 0,867 → h_t = 0,75 × 0,867 + 0,25 × 0,5 = 0,775.

**Exemple du projet.** Trace réelle de P001 au 3ᵉ essai, dimension 1 : r = 0,584, z = 0,258, n = 0,867, h = 0,839. Le laboratoire affiche les 12 dimensions de chaque porte, recalculées sur le checkpoint évalué (la trace est vérifiée égale à `nn.GRUCell` dans les tests).

**Masques.** Pour un historique de 1 ou 2 essais, les pas de padding **conservent** l'état précédent : h_t = m_t · GRU(x_t, h_{t−1}) + (1 − m_t) · h_{t−1}.

**Fichiers.** `axis7/multimodal/models.py` (`MultimodalGRU`, trace), `tests/test_multimodal.py`.

**Questions.** *« Pourquoi un GRU et pas un LSTM ou un Transformer ? »* — Trois pas de temps et 8 personnes : un GRU de 12 dimensions a déjà trop de paramètres pour ces données ; un Transformer n'apporterait rien de défendable. *« Que représente la dimension 3 ? »* — Rien de nommé ; nous ne l'interprétons pas.

## 9. EnhancedGRU, Softplus, pertes, rétropropagation, normalisation

* **EnhancedGRU** (historique O08) : GRU + embedding d'item + tête dense. `MultimodalGRU` reprend ce patron (T09 : pas de nouveau réseau audiovisuel).
* **Softplus** : ŷ = log(1 + e^a) > 0, car un PD est positif. Exemple : a = −2 → ŷ = 0,127 ; a = 0 → 0,693.
* **Perte** : MSE en full-batch, L = (1/N) Σ (ŷ_i − y_i)². Sélection du modèle sur la **MAE** de validation T4 (4 échantillons), patience 25, au plus 150 époques.
* **Rétropropagation à travers le temps** : le gradient de L remonte de la tête vers h_3, puis h_2, h_1 via les portes ; écrêtage de la norme à 1,0 ; optimiseur AdamW (lr 0,01, weight decay 0,03).
* **Normalisation** : moyenne et écart-type calculés **sur les seules personnes d'entraînement** de chaque pli, puis appliqués à validation et test (sinon fuite).

**Question.** *« Pourquoi MSE à l'entraînement et MAE à l'évaluation ? »* — MSE est dérivable partout et stable ; MAE est lisible en unités PD et moins sensible à un participant extrême. Les deux choix sont fixés dans le protocole v1 avant les résultats.

## 10. Time-Aware GRU (étude temporelle Yousician)

**Intuition.** Si l'on n'a pas pratiqué depuis longtemps, la mémoire doit s'atténuer.

**Technique.** Variante `past_gaps` : log1p(écart en jours) est écrit dans le canal de difficulté existant de chaque pas ; le nombre de paramètres reste **12 781** dans les deux variantes. Une décroissance optionnelle h ← h · exp(−softplus(d) · log1p(jours)) existe dans `MultimodalGRU` mais **n'est pas utilisée sur Violin AR**, qui n'a pas de dates.

**Résultats (6 entraînements réels, MAE test).**

| Graine | GRU | GRU + écarts passés | Différence |
|---|---:|---:|---:|
| 42 | 0,090861 | 0,090643 | −0,000218 |
| 17 | 0,087449 | 0,087304 | −0,000145 |
| 83 | 0,094723 | 0,094972 | +0,000249 |
| Moyenne ± é.-t. | 0,091011 ± 0,003639 | 0,090973 ± 0,003845 | −0,000038 |

Reproduction exacte de la Phase 7 (écart max 9,1 × 10⁻¹⁰). Les contrôles non neuronaux restent meilleurs ou équivalents (arbres boostés graine 42 : 0,090578 ; fréquence historique graine 17 : 0,085350).

**Question.** *« Le temps aide-t-il ? »* — Pas de manière mesurable : −0,00004 en moyenne, signe qui change selon la graine. Nous ne revendiquons aucun gain.

## 11. Baselines ML

* **Persistance (`last-observed`)** : ŷ_{t+1} = y_t.
* **Constante** : moyenne du PD des personnes d'entraînement.
* **Ridge** (α = 1) et **arbres** (HistGradientBoosting : 100 itérations, 3 feuilles, 5 exemples minimum par feuille, l2 = 1, lr 0,05) sur un vecteur aplati : 3 pas d'historique complétés par des zéros + masque + contexte.

**Question.** *« Pourquoi des baselines aussi simples ? »* — Parce qu'avec 22 prévisions T4, un modèle complexe doit d'abord battre « répéter la dernière valeur ». Il ne le fait pas.

## 12. LOPO et MAE

**LOPO (Leave-One-Person-Out).** Pour chaque personne testée : les 2 personnes suivantes en validation, les 8 autres en entraînement. 11 plis, 3 graines (42, 43, 44) pour le GRU.

**MAE.** Moyenne des MAE **par personne** (chaque personne pèse autant), RMSE poolée. Test principal : 22 prévisions T4 (2 séquences × 11) ; test secondaire : 66 transitions.

**Exemple chiffré (P001, persistance).** 3D F1 : |0,12084 − 0,12095| = 0,00011 ; 2D F2 : |0,21037 − 0,19598| = 0,01439 ; MAE P001 = 0,00725.

**Question.** *« Pourquoi pas un découpage aléatoire des essais ? »* — Les essais d'une même personne se ressemblent ; les mélanger entre entraînement et test ferait fuir l'identité de la personne.

## 13. Résultats et pourquoi la persistance bat le GRU

**Test principal (T4, 11 personnes), MAE :** persistance 0,0257 ; arbres-H 0,0284 ; GRU-H graine 42 0,0324 ; constante 0,0462 ; Ridge-H 0,0437.

**Variabilité des graines (recalculée sans réentraînement) :**

| Condition | 42 | 43 | 44 | Moyenne ± é.-t. |
|---|---:|---:|---:|---:|
| GRU-H | 0,0324 | 0,0435 | 0,0322 | 0,0360 ± 0,0064 |
| GRU-HS | 0,0364 | 0,0380 | 0,0498 | 0,0414 ± 0,0073 |

**Post-hoc (non pré-enregistré) modèle − persistance** : GRU-H s42 +0,0067 [IC95 −0,0081 ; +0,0245], meilleur que la persistance pour 3/11 personnes ; arbres-H +0,0026 [−0,0169 ; +0,0267], 6/11 ; Ridge-H +0,0180 [+0,0065 ; +0,0302]. Tous les écarts sont positifs.

**Pourquoi.** (1) Le PD varie peu d'un essai à l'autre : la dernière valeur est déjà une très bonne prévision. (2) 8 personnes d'entraînement ne suffisent pas pour apprendre une dynamique plus fine que « ça reste pareil ». (3) Le GRU ajoute de la variance d'optimisation (écart-type entre graines 0,0064, du même ordre que l'écart avec la persistance). (4) Un cas extrême (P006 : persistance 0,039 contre 0,147 pour le GRU) pèse lourd avec 11 personnes.

**Secondaire (66 transitions).** GRU-H graine 44 a la plus petite MAE (0,0313) devant arbres-H (0,0315) et persistance (0,0336) : différence minuscule, une seule graine, non pré-déclarée. On la mentionne, on ne la revendique pas.

## 14. Ablations

* **H vs HS** : HS n'améliore pas (0,0364 contre 0,0324 en graine 42). Explication : les 5 variables de partition sont redondantes avec l'identité du fragment déjà fournie à H.
* **HC, HSC** : non exécutées faute de poids (abstention).
* **Écarts temporels** : neutre (section 10).

## 15. Fuites de données (et comment elles sont bloquées)

| Risque | Garde |
|---|---|
| Même personne en entraînement et en test | LOPO par personne |
| Normalisation calculée sur le test | Statistiques du pli d'entraînement seulement |
| Choix d'époque sur le test | Validation sur 2 autres personnes |
| Futur visible dans l'historique | Le curseur « essais observés » coupe l'historique ; test e2e « history cutoff discards future observations » |
| Résultat révélé avant la prévision | Bouton « Révéler » séparé, désactivé pendant le calcul |
| Hyperparamètres ajustés après coup | Protocole v1 haché (`protocol_sha256 5ac17746…`) ; réplique r1 identique au bit près |

## 16. Intégration fonctionnelle ≠ bénéfice prédictif

**Intégration fonctionnelle** : les données circulent de bout en bout, les contrats sont respectés, les tests passent (615 tests réussis dans la régression finale). **Bénéfice prédictif** : l'information ajoutée réduit l'erreur hors personne de façon reproductible. Nous démontrons le premier pour H et HS, la préparation du premier pour HC/HSC, et **pas** le second.

## 17. Limites à dire spontanément

11 personnes et intervalles larges ; pas de dates sur Violin AR ; PD = ressemblance gestuelle, pas maîtrise ; aucune transcription OMR acceptée ; coordination non raccordée ; trois graines ≠ trois cohortes ; comparaisons avec la persistance post-hoc.
