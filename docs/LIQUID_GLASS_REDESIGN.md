# Pupitre · refonte « Liquid Glass » (branche `design/liquid-glass`)

Refonte visuelle, de composition et d’interaction de l’espace apprenant Pupitre et du Laboratoire. Base : `c68691e`
(branche `multimodal/gru-integration`), inchangée et récupérable à tout moment.

Rien n’est modifié dans le backend, les API, la base, les modèles (MultimodalGRU, EnhancedGRU, GraphNet), les poids,
les règles pédagogiques, la correction des exercices ni les résultats scientifiques. Le seul fichier JavaScript de page
réécrit est `web/ds/pages/modeles.js`, pour sa présentation : mêmes appels, mêmes valeurs, mêmes phrases.

## Système de design

| Fichier | Rôle |
|---|---|
| `web/ds/glass.css` | Fondation : jetons (matériaux de verre, surfaces, filets, ombres, rayons 8/14/22/28 px, mouvement), matériau de verre partagé avec repli opaque, coque flottante, commandes, champs, dialogues, toasts, squelettes, transitions entre pages, mouvement et transparence réduits. |
| `web/ds/glass-pages.css` | Compositions page par page (Aujourd’hui, Pratiquer, Compétences, Progression, Historique, Profil, Partition, rapports de coordination, Modèles prédictifs). |
| `web/ds/glass-lab.css` | Même langage pour le Laboratoire et les pages de recherche (`declic.css`), avec un thème sombre composé à partir de leurs jetons. |

Règle directrice : **le verre est réservé à ce qui se manipule ou oriente** (barre flottante, barre d’onglets mobile,
menus, dialogues, rails de filtres, barre de séance, en-têtes de jour collants). **Le contenu reste opaque** : panneaux,
tableaux, graphiques, corrections, estimations. L’identité est conservée : couleurs de famille, orange d’action,
Atkinson Hyperlegible (Bodoni Moda au Laboratoire), pads et motifs, tutoiement, terminologie. La portée (cinq filets)
sert de motif discret dans les zones d’accueil.

## Par page

- **Coque** : barre flottante en verre ; la section active est une lentille marquée du trait orange, qui glisse d’une
  page à l’autre (View Transitions). Sur mobile, barre d’onglets flottante en bas, cibles de 54 px.
- **Aujourd’hui** : héros « prochaine action » (titre, progression, bouton principal à droite) ; le programme de la
  séance devient une piste de séquenceur, un pad teinté par exercice avec sa raison et ses derniers essais. Le tableau
  de bord met d’abord « Ce qui tient, ce qui résiste » (avec « À renforcer » en tête), puis dernières séances et
  trajectoire, puis comparaison et exploration.
- **Pratiquer** : recommandations teintées par famille ; rail de filtres collant en verre ; chaque exercice porte une
  bande de couleur de famille avec son motif ; « S’entraîner » prend la couleur de la famille (l’orange reste pour la
  prochaine action recommandée) ; états acquis / à reprendre / mesure lisibles.
- **Séance** : barre de séance en verre, scène calme, estimation MultimodalGRU (probabilité, mention expérimentale,
  modalités utilisées ou indisponibles) inchangée dans son contenu, lisible dans les deux thèmes.
- **Compétences** : « À renforcer » d’abord (accent orange), groupes en panneaux, lignes séparées par des filets.
- **Progression / Historique / Profil** : sections en feuilles, sélecteurs de niveau en rail segmenté ; jours de
  l’historique en en-têtes collants, séances d’un jour dans une seule liste ; statistiques du profil en grands chiffres.
- **Partition** : « Jouer seul » et « Jouer ensemble » deviennent deux grandes cartes teintées par famille ; formulaires
  en pistes de console par musicien ; validations et exemples inchangés.
- **Rapports de coordination et Bilans croisés** : le résultat devient une scène à part, lue dans l’ordre numéroté
  (attaques → carte des décalages → chaque musicien → bilan croisé), grands chiffres de synthèse.
- **Modèles prédictifs d’O08** : tableau de bord de recherche — « Qui décide ? » en deux colonnes (décide / prédit sans
  décider), chiffres clés, ligne MultimodalGRU mise en évidence, preuves **synthétiques (bleu)** et **historique réel
  (vert)** marquées et teintées différemment, figures en grille avec agrandissement, et les neuf figures exportées
  accessibles dans une galerie repliée.
- **Laboratoire** : les deux études récentes (Modèles prédictifs, Violin AR) en cartes vedettes sous le titre ;
  sommaire en rail de verre ; toutes les sections et anciennes interfaces conservées.

## Performance

Mesuré le 9 décembre 2026 avec Edge headless (CDP), 1440 × 900, même base de test, version stable (`c68691e`, port 8796)
contre cette branche (port 8795). Pour chaque page, médiane de deux mesures après un chargement de chauffe.
« Prête » : délai jusqu’à l’affichage des données de la page. « load » : fin du chargement du document.

| Page | Prête, stable | Prête, Liquid Glass | load, stable | load, Liquid Glass |
|---|---:|---:|---:|---:|
| Aujourd’hui | 436 ms* | 184 ms | 151 ms | 130 ms |
| Pratiquer | 137 ms | 186 ms | 42 ms | 96 ms |
| Compétences | 136 ms | 269 ms | 34 ms | 112 ms |
| Progression | 292 ms | 184 ms | 246 ms | 92 ms |
| Historique | 182 ms | 190 ms | 192 ms | 86 ms |
| Séance | 139 ms | 131 ms | 102 ms | 99 ms |
| Jouer ensemble | 127 ms | 137 ms | 80 ms | 85 ms |
| Modèles prédictifs | 173 ms | 121 ms | 112 ms | 77 ms |
| Laboratoire | 137 ms | 169 ms | 107 ms | 136 ms |

\* première page servie, cache froid.

Toutes les pages sont prêtes en moins de 300 ms dans les deux versions ; les écarts (quelques dizaines de
millisecondes dans un sens ou dans l’autre) sont du même ordre que la variation d’une mesure à l’autre. Aucune image de
plus de 33 ms n’a été relevée pendant un défilement programmé de 1,5 s. Les compteurs de recalcul de style et de mise
en page de Chrome sont restés trop proches de zéro pour départager les versions. Les trois feuilles ajoutent environ
48 Ko de CSS non compressé, mises en cache. Le flou d’arrière-plan ne touche que de petites surfaces (barres, menus,
dialogues, rails), jamais le contenu défilant ; il disparaît avec « réduire la transparence », et le mouvement avec
« réduire les animations ». Ces mesures ont été prises sur la machine de développement, pas sur un portable Iris Xe :
c’est à vérifier sur la machine de démonstration.

## Vérifications

| Vérification | Résultat |
|---|---|
| `pytest` (suite complète) | 760 réussis, 1 ignoré (identique à la version stable ; dont les tests du rejeu vivant, après correction de `living.html`) |
| Empreintes SHA-256 des points de contrôle, poids et bases (1 056 fichiers) | identiques avant / après |
| Fichiers modifiés depuis `c68691e` | uniquement `web/` et `docs/` ; seul script de page touché : `web/ds/pages/modeles.js` |
| Parcours fonctionnel (Edge headless, base de test isolée) | 11 pages apprenant et Laboratoire démarrent sans erreur JS ; menu profil, dialogue de création ouvert puis annulé ; bascule clair / sombre ; visionneuse de figures (14 vignettes, image chargée, fermeture) ; sections synthétique et réelle présentes |
| Séance | estimation MultimodalGRU affichée **avant** la réponse (43 %, 4 modalités indiquées) ; réponse au clavier → correction « Pas encore… 2 notes justes sur 3 » et message du coach |
| Captures | 12 pages × bureau / mobile × clair / sombre dans `docs/assets/liquid-glass/` (`before-*` = version stable, `after-*` = cette branche, `overview-desktop.png` = planche) |
| Non fait | `npm run test:browser` (Playwright absent, non installé) ; mesures sur Iris Xe ; rapport individuel de coordination non capturé (aucune prise enregistrée dans la base de test) |

## Lancer

```powershell
git switch design/liquid-glass
.\Launch.ps1 -Restart -Open
```

## Revenir à la version stable

```powershell
git switch multimodal/gru-integration   # c68691e, inchangée
```

Sur cette branche, retirer les balises `glass.css`, `glass-pages.css` et `glass-lab.css` des pages rend l’ancienne
apparence (sauf `modeles.js`, à restaurer depuis `c68691e`).
