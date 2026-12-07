# Résultats du benchmark multimodal synthétique

**SIMULATION CONTRÔLÉE. Aucune validation sur de nouveaux apprenants humains.**

Cellules terminées : 46 ; matrice principale : 35/48 ; checkpoints DL principaux/extensions : 207.

Les chiffres suivants sont des MAE de fraction de notes correctes, sans unité. Ils ne sont pas comparables aux MAE de PD Violin AR. GRU = moyenne des MAE des trois graines ; ± indique leur écart-type, pas un intervalle de confiance de généralisation humaine.

| Régime / informations | Persistance | HistGB | EnhancedGRU ± SD |
|---|---:|---:|---:|
| A / H | 0.06839 | 0.05544 | 0.06337 ± 0.00078 |
| A / HC | 0.06839 | 0.05609 | 0.06448 ± 0.00130 |
| A / HS | 0.06839 | 0.05779 | 0.06297 ± 0.00068 |
| A / HSC | 0.06839 | 0.05620 | 0.06289 ± 0.00046 |
| A / HSCT | 0.06839 | 0.05596 | 0.06209 ± 0.00123 |
| A / HT | 0.06839 | 0.05596 | 0.06326 ± 0.00060 |
| B / H | 0.06271 | 0.04319 | 0.05360 ± 0.00076 |
| B / HC | 0.06271 | 0.04307 | 0.05198 ± 0.00151 |
| B / HS | 0.06271 | 0.04099 | 0.05542 ± 0.00154 |
| B / HSC | 0.06271 | 0.04291 | 0.05445 ± 0.00097 |
| B / HSCT | 0.06271 | 0.04089 | 0.05491 ± 0.00043 |
| B / HT | 0.06271 | 0.04407 | 0.05361 ± 0.00041 |
| C / H | 0.08438 | 0.06230 | 0.07090 ± 0.01028 |
| C / HC | 0.08438 | 0.06278 | 0.06534 ± 0.00045 |
| C / HS | 0.08438 | 0.06181 | 0.06871 ± 0.01060 |
| C / HSC | 0.08438 | 0.06226 | 0.06264 ± 0.00068 |
| C / HSCT | 0.08438 | 0.06299 | 0.06410 ± 0.00129 |
| C / HT | 0.08438 | 0.06367 | 0.07086 ± 0.01025 |
| D / H | 0.11345 | 0.07097 | 0.07855 ± 0.00401 |
| D / HC | 0.11345 | 0.07535 | 0.07681 ± 0.00246 |
| D / HS | 0.11345 | 0.07261 | 0.07653 ± 0.00180 |
| D / HSC | 0.11345 | 0.07461 | 0.07503 ± 0.00136 |
| D / HSCT | 0.11345 | 0.07341 | 0.07659 ± 0.00067 |
| D / HT | 0.11345 | 0.07080 | 0.07866 ± 0.00362 |
| E / H | 0.08703 | 0.07740 | 0.10723 ± 0.00051 |
| E / HC | 0.08703 | 0.07303 | 0.07663 ± 0.00105 |
| E / HS | 0.08703 | 0.07462 | 0.09727 ± 0.01982 |
| E / HSC | 0.08703 | 0.06951 | 0.07481 ± 0.00060 |
| E / HSCT | 0.08703 | 0.07073 | 0.07520 ± 0.00066 |
| E / HT | 0.08703 | 0.08036 | 0.11014 ± 0.00264 |
| F / H | 0.10421 | 0.07912 | 0.08106 ± 0.00113 |
| F / HC | 0.10421 | 0.07992 | 0.08172 ± 0.00199 |
| F / HS | 0.10421 | 0.07850 | 0.07791 ± 0.00055 |
| F / HSC | 0.10421 | 0.07922 | 0.08090 ± 0.00047 |
| F / HT | 0.10421 | 0.07986 | 0.08017 ± 0.00076 |

## Réponses aux questions scientifiques

Les réponses ci-dessous décrivent les expériences exécutées, sans sélectionner les seuls résultats favorables. Les intervalles appariés par apprenant sont dans `paired-comparisons.json`. Aucun seuil de pertinence pédagogique humaine n’a été fixé.

- **Davantage de données ?** Régime C, N=100 → 5000 : EnhancedGRU MAE 0.08528 → 0.06239 ; HistGB 0.06726 → 0.06024. L’ensemble de la courbe, y compris ses non-monotonies, est conservé.

- **Historiques plus longs ?** Même essai cible 60 et mêmes apprenants : L=1 : 0.06562; L=4 : 0.06409; L=10 : 0.06319; L=20 : 0.06410; L=50 : 0.06351. Une longueur supérieure ne garantit pas un gain.

- **Partition ?** Différences MAE GRU (avec − référence ; négatif = réduction descriptive) : A -0.00039, B +0.00182, C -0.00219, D -0.00202, E -0.00996, F -0.00315. Les variables ajoutées et le modèle changent ensemble dans cette comparaison de modalités ; les comparaisons ML/DL à information égale restent séparées.

- **Coordination ?** Différences MAE GRU (avec − référence ; négatif = réduction descriptive) : A +0.00111, B -0.00162, C -0.00556, D -0.00173, E -0.03060, F +0.00066. Les variables ajoutées et le modèle changent ensemble dans cette comparaison de modalités ; les comparaisons ML/DL à information égale restent séparées.

- **Fusion complète ?** Différences MAE GRU (avec − référence ; négatif = réduction descriptive) : A -0.00127, B +0.00131, C -0.00680, D -0.00196, E -0.03203. Les variables ajoutées et le modèle changent ensemble dans cette comparaison de modalités ; les comparaisons ML/DL à information égale restent séparées.

- **Temporalité après S/C ?** Différences MAE GRU (avec − référence ; négatif = réduction descriptive) : A -0.00080, B +0.00046, C +0.00145, D +0.00155, E +0.00038. Les variables ajoutées et le modèle changent ensemble dans cette comparaison de modalités ; les comparaisons ML/DL à information égale restent séparées.

- **Time-Aware GRU ?** A : 0.06205 (Enhanced 0.06209, persistance 0.06839); B : 0.05487 (Enhanced 0.05491, persistance 0.06271); C : 0.06429 (Enhanced 0.06410, persistance 0.08438); D : 0.07673 (Enhanced 0.07659, persistance 0.11345); E : 0.07491 (Enhanced 0.07520, persistance 0.08703). Les résultats négatifs sont inclus.

- **Residual GRU ?** A : 0.06895 (Enhanced 0.06209, persistance 0.06839); B : 0.05768 (Enhanced 0.05491, persistance 0.06271); C : 0.07415 (Enhanced 0.06410, persistance 0.08438); D : 0.08522 (Enhanced 0.07659, persistance 0.11345); E : 0.08024 (Enhanced 0.07520, persistance 0.08703). Les résultats négatifs sont inclus.

- **Quand le ML reste-t-il plus précis ?** HistGB a une MAE inférieure à la moyenne EnhancedGRU dans les cellules suivantes : A/H, A/HC, A/HS, A/HSC, A/HSCT, A/HT, B/H, B/HC, B/HS, B/HSC, B/HSCT, B/HT, C/H, C/HC, C/HS, C/HSC, C/HSCT, C/HT, D/H, D/HC, D/HS, D/HSC, D/HSCT, D/HT, E/H, E/HC, E/HS, E/HSC, E/HSCT, E/HT, F/H, F/HC, F/HSC, F/HT. Comparaison descriptive, sans sélection de gagnant pour servir un vrai apprenant.

- **Ordre des événements anciens ?** Ablation C : MAE GRU 0.06575, référence complète 0.06410. Trois graines, même cohorte test et même cible. Voir également les stress tests ; une différence isolée ne démontre pas un bénéfice universel.

- **Masques de disponibilité ?** Ablation C : MAE GRU 0.06433, référence complète 0.06410. Trois graines, même cohorte test et même cible. Voir également les stress tests ; une différence isolée ne démontre pas un bénéfice universel.

- **Masques sous modalités manquantes** : résultats exécutés dans `mask-comparison/complete.json`. Modèles C gelés, aucune adaptation à ces observations de test. Le transfert inter-régimes est une extension exploratoire séparée avec nouvelles populations.

- **Transfert inter-régimes sur de nouveaux tests indépendants** : résultats exécutés dans `cross-regime/complete.json`. Modèles C gelés, aucune adaptation à ces observations de test. Le transfert inter-régimes est une extension exploratoire séparée avec nouvelles populations.

## Tâches complémentaires O08

| Régime | Logistique log-loss | GRU log-loss moyenne ± SD | Sonde GRU : MAE compétences moyenne |
|---|---:|---:|---:|
| A | 0.00198 | 0.00950 ± 0.00020 | 0.11122 |
| B | 0.00028 | 0.00930 ± 0.00193 | 0.09271 |
| C | 0.12514 | 0.12235 ± 0.00467 | 0.07921 |
| D | 0.51200 | 0.46627 ± 0.00203 | 0.10275 |

Les scores de compétences ci-dessus concernent un readout auxiliaire supervisé avec la vérité synthétique train, après gel de l’encodeur. Les contrôles constante et Ridge de fenêtre, les corrélations par compétence, les F1 de faiblesses et la calibration binaire complète sont conservés dans chaque fichier secondaire. Les classes peuvent être très déséquilibrées, particulièrement dans A : accuracy seule est trompeuse.

## Limites et statut des producteurs

Les références symboliques sont exactes par construction ; elles ne sont pas une transcription optique. Les observations de coordination sont simulées. Aucun GraphNet original n’a été exécuté dans ces expériences. Les sérialiseurs MusicXML/MIDI gelés servent uniquement à démontrer la compatibilité de format.
Le régime A visait une forte persistance latente ; la dernière observation contient néanmoins du bruit de performance et peut être surpassée par une moyenne historique. Son nom ne démontre donc pas une dominance empirique de la baseline dernière valeur.
Le régime H associe des familles inconnues à un décalage de population : il teste un stress OOD combiné, sans isoler causalement chacun de ses facteurs. Le régime G ajoute du bruit aux descripteurs S ; les perturbations événementielles OMR du sous-ensemble média sont une démonstration distincte, pas une nouvelle étude d’erreurs optiques.
La variante temporelle applique une décroissance apprise à l’état de requête et reçoit les écarts historiques. Elle ne reproduit pas intégralement GRU-D ou T-LSTM. Les sondes de compétences utilisent la vérité synthétique train comme supervision auxiliaire du readout ; ce n’est pas une validation d’une compétence humaine.
Les bénéfices observés ne s’appliquent qu’aux générateurs, paramètres, cibles et populations décrits. Il faut encore des trajectoires humaines appariées, des sorties réelles de producteurs et une évaluation indépendante pour conclure sur le terrain.

## Préservation du travail antérieur

Les résultats SingPAD, Yousician, AMME et Violin AR restent distincts. Le résultat réel négatif Violin AR demeure : persistance MAE ≈0,0257 contre GRU H ≈0,0360. La simulation ne démontre pas que le manque de données est la cause de cet écart réel.

## Reproduction

Voir `docs/synthetic/COMMANDES.md`, `preregistration.json`, son hash et l’amendement 01. Le pilote est exclu des résultats finaux. Aucun ajustement du générateur ou des hyperparamètres n’a été fait pour obtenir une victoire du DL après observation du test.
