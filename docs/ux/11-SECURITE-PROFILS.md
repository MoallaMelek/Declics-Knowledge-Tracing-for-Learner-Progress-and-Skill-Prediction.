# Profils : ce qui protège, ce qui ne protège pas

**DÉCLIC est un démonstrateur local.** Le sélecteur de profils n'est ni une authentification, ni une autorisation, ni une isolation de données.

## Sondes effectuées (copie jetable de la base)

| Sonde | Résultat |
|---|---|
| Lister les profils sans identification | autorisé : noms et identifiants de tous les profils |
| Lire la progression ou exporter un profil quelconque | autorisé (200) |
| Supprimer un profil par son identifiant | autorisé (200) ; la confirmation n'existe que dans l'interface |
| En-tête `Host` étranger | accepté (200) : un site malveillant pourrait lire les données par réaffectation DNS |
| Pré-requête d'un autre site (DELETE) | refusée (405, aucun en-tête CORS) |
| Création depuis un autre site en `text/plain` | refusée (422) |
| Identifiant inconnu ou avec `../` | 404 |
| Nom de 500 caractères | 422 (limite à 40) |

Les corps des requêtes apprenant sont aussi limités à 64 Kio et les modèles d'entrée refusent les champs hors bornes.

## Ce qui protège aujourd'hui

Seul le fait d'écouter sur `127.0.0.1` (c'est ce que fait `Launch-Demo.ps1`). Ne lancez pas avec `--host 0.0.0.0` et n'exposez pas le port.

## Avant tout déploiement public (non fait)

1. Authentification réelle (comptes, sessions, mots de passe ou fournisseur d'identité).
2. Autorisation côté serveur : chaque route `learners/{id}`, `sessions/{id}`, `items/{id}` vérifie que l'objet appartient au compte.
3. Liste de profils limitée au compte ; routes du laboratoire séparées et protégées.
4. `TrustedHostMiddleware`, HTTPS, limitation de débit, journal des suppressions, sauvegardes.

Mesure simple proposée, non appliquée avant la soutenance : `TrustedHostMiddleware(allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])`. Elle fermerait la réaffectation DNS, mais touche `axis7/server.py`, partagé avec le travail scientifique : à décider avec Work.
