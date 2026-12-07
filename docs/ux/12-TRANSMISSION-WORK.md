# Transmission à Work : brancher plus tard un modèle validé

Rien n'est intégré ni simulé. Aucun changement scientifique n'est demandé par ce document.

## Ce que l'interface lit aujourd'hui (`GET /api/learn/learners/{id}/progress` → `o08`)

- `reference_model` : formule transparente (pas un réseau de neurones).
- `predictions`, `upcoming` : `status` (`ok`, `abstained`), `p`, `baseline`, `n_skill`.
- `neural_models` : `status = abstained` avec la raison.

Affichages existants : détail sous la recommandation (`ds/pages/today.js`), « Détails techniques » du bilan (`ds/pages/session.js`), laboratoire (`parcours.html#o08`).

## Contrat de présentation proposé pour une sortie validée

```json
{
  "kind": "prediction",
  "quantity": "p_success",
  "value": 0.0,
  "uncertainty": null,
  "exercise": "…", "level": 1, "skill": "…",
  "source": {"model_id": "…", "family": "rule | elo | ml | dl", "version": "…", "trained_on": "human | synthetic"},
  "eligibility": {"status": "ok | abstained | unavailable", "reason": "…"},
  "modalities": {"used": [], "missing": []},
  "computed_at": "ISO 8601"
}
```

Règles d'affichage : une sortie n'apparaît que si `eligibility.status = ok` ; `uncertainty = null` n'affiche aucun intervalle ; `trained_on = synthetic` n'est jamais montré sur un profil réel ; le texte distingue observation, estimation, prévision et règle ; une prévision est enregistrée avant la réponse (ordre actuel à conserver).

Emplacements : estimation de réussite et provenance sous la recommandation ; compétences estimées dans le détail d'une compétence, à côté de la réussite observée et jamais à sa place ; difficultés dans « À surveiller » du bilan.

## OMR et coordination (en attente des fichiers de la collègue)

Le contenu de l'archive n'est pas connu. Emplacements à prévoir quand les contrats seront validés : partition de référence et performance analysée dans la correction (`ds/review.js`, une section par type d'observation) ; observations temporelles sur les pistes déjà utilisées pour le rythme ; résultats de comparaison dans le bilan ; état « modalité indisponible » avec sa raison.

## Constats à connaître

- `progress.days` groupe par date UTC. Les pages apprenant comptent désormais les jours locaux à partir de `timeline` ; `parcours.html` (laboratoire) utilise encore `days`.
- `summary.newly_mastered` est corrigé (`learning.newly_mastered`) : seules les réponses jusqu'à la fin de la séance comptent.
- `summary.next_plan` reste calculé au moment de la lecture ; l'interface le présente comme tel.
- Rythme : `tolerance_beats` est en battements, à 90 bpm.
