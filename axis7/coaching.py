"""Local, rule-based coaching messages for Pupitre (no external API, no randomness).

The message after an answer recalls the neural estimate that was really computed and stored *before*
the answer (dl_predictions), only if the learner saw it. The wording variant is chosen from a hash of
the item id, so a reload shows the same sentence. Rules:
- a single success is never called progress; trends need at least three answers on the same exercise;
- a wrong neural estimate is never described as a weakness of the learner: when the network was
  confident and the answer is wrong, the message talks about the question, not about the person;
- no percentage is ever written unless it is the stored estimate.
"""
from __future__ import annotations

import hashlib

VERSION = 'declic-coach-v1'
HIGH, LOW = 0.70, 0.40


def pct(p):
    """French percentage with a narrow no-break space, as displayed before the answer."""
    return f'{round(p * 100)} %'


def _pick(item_id, key, variants):
    digest = hashlib.sha256(f'{item_id}:{key}'.encode()).digest()
    return variants[digest[0] % len(variants)]


# Main sentence: outcome x prior estimate. {p} is the stored estimate, formatted.
MAIN = {
    'ok_high': ['Ta réussite était estimée à {p}, et tu as trouvé la bonne réponse. Bravo !',
                'Estimation à {p} : tu as confirmé. Bien joué !',
                'On s’attendait à {p} de chances, et c’est réussi. Continue comme ça.'],
    'ok_mid': ['Ta réussite était estimée à {p} : rien n’était joué d’avance, et tu as réussi.',
               'Avec une estimation de {p}, cette question pouvait basculer des deux côtés. Réussie !',
               'Estimée à {p}, cette question est réussie. Bien vu.'],
    'ok_low': ['Avec une estimation de {p}, tu as réussi une question qui semblait difficile. Bien joué !',
               'Seulement {p} de chances estimées, et pourtant tu as trouvé. Très beau réflexe.',
               'Cette question semblait exigeante (estimation à {p}), et tu l’as réussie.'],
    'ko_high': ['Ta réussite était estimée à {p}, mais cette question t’a posé problème. Regardons la correction ensemble.',
                'Estimée à {p}, cette question t’a résisté cette fois. La correction ci-dessous montre ce qui s’est passé.',
                'On s’attendait à une réussite ({p}), ce n’est pas le cas cette fois. Prenons le temps de revoir la réponse.'],
    'ko_mid': ['Ta réussite était estimée à {p} : une question à mi-chemin. La correction va t’aider à trancher la prochaine fois.',
               'Avec {p} estimés, c’était une question délicate. Regardons ensemble la bonne réponse.',
               'Estimation à {p}, réponse à revoir : la correction est juste en dessous.'],
    'ko_low': ['Cet exercice semblait exigeant ({p} estimés). Prenons le temps de comprendre la réponse.',
               'Une question difficile pour toi en ce moment ({p} estimés) : c’est normal de se tromper ici.',
               'Estimée à {p}, cette question était ambitieuse. La correction te donne la clé.'],
    # Confident estimate but several misses in a row on this exercise: say plainly that the estimate lags.
    'ko_high_streak': ['L’estimation ({p}) n’a pas encore suivi tes dernières réponses : cet exercice te résiste en ce moment.',
                       'Le réseau restait optimiste ({p}), mais tes dernières réponses montrent que cet exercice mérite d’être revu.'],
    # No estimate shown (hidden, abstained or unavailable): outcome only, never a figure.
    'ok_none': ['Bonne réponse !', 'C’est juste, bien joué.', 'Réussi !'],
    'ko_none': ['Pas encore : regardons la correction ensemble.', 'Cette fois, ce n’est pas la bonne réponse. La correction est juste en dessous.',
                'Ce n’est pas la bonne réponse, mais la correction va t’aider.'],
}

# Optional second sentence from what really happened on this exercise.
CONTEXT = {
    'first': ['C’était ta première question de ce type.', 'Première rencontre avec cet exercice : tout reste à découvrir.'],
    'back': ['Après une erreur sur ce même exercice, tu retrouves la bonne réponse.', 'Tu rebondis bien après l’erreur précédente sur cet exercice.'],
    'streak_ok': ['{n} bonnes réponses de suite sur cet exercice.', 'Déjà {n} réussites d’affilée ici.'],
    'streak_ko': ['Cet exercice te résiste en ce moment ({n} erreurs de suite) : ralentis, réécoute, et appuie-toi sur la correction.',
                  '{n} erreurs d’affilée ici : c’est un signal pour revoir calmement, pas un échec.'],
    'recent_errors': ['Les erreurs reviennent sur cet exercice ({k} sur tes {n} dernières réponses) : la correction mérite un moment.'],
}


def message(item_id, correct, estimate, shown, exercise_history):
    """Return the coaching message for one answer.

    estimate: the stored neural estimate (dict with status/p) or None.
    shown: whether the estimate was displayed before the answer.
    exercise_history: earlier answers (bool, oldest first) on the same exercise, *excluding* this one.
    """
    p = estimate.get('p') if estimate and estimate.get('status') == 'ok' else None
    use_p = p is not None and bool(shown)
    band = None if not use_p else ('high' if p >= HIGH else 'low' if p < LOW else 'mid')
    seq = list(exercise_history) + [bool(correct)]
    run = 1
    for prev in reversed(seq[:-1]):
        if prev == seq[-1]:
            run += 1
        else:
            break
    key = f"{'ok' if correct else 'ko'}_{band or 'none'}"
    if key == 'ko_high' and run >= 3:
        key = 'ko_high_streak'
    text = _pick(item_id, key, MAIN[key]).format(p=pct(p) if use_p else '')
    context, ckey = None, None
    if len(seq) == 1:
        ckey = 'first'
    elif correct and run >= 3:
        ckey = 'streak_ok'
    elif correct and seq[-2] is False:
        ckey = 'back'
    elif not correct and run >= 3 and key != 'ko_high_streak':
        ckey = 'streak_ko'
    elif not correct and key != 'ko_high_streak':  # that main sentence already says it
        last = seq[-6:]
        k = last.count(False)
        if len(last) >= 4 and k >= 3:
            ckey = 'recent_errors'
            context = _pick(item_id, ckey, CONTEXT[ckey]).format(k=k, n=len(last))
    if ckey and context is None:
        context = _pick(item_id, ckey, CONTEXT[ckey]).format(n=run)
    return {'version': VERSION, 'text': text, 'context': context, 'key': key, 'context_key': ckey,
            'estimate_used': use_p, 'p': p if use_p else None}


def before_text(estimate, history_n, min_history):
    """What the learner sees above a question. Never a figure that is not the stored estimate."""
    if not estimate:
        return {'state': 'unavailable', 'text': 'Estimation momentanément indisponible.'}
    if estimate.get('status') == 'ok':
        return {'state': 'ok', 'text': f"Chance estimée de réussite : {pct(estimate['p'])}", 'p': estimate['p']}
    reason = estimate.get('reason')
    if reason == 'historique_court':
        left = max(1, min_history - (history_n or 0))
        return {'state': 'building', 'text': 'Ton profil d’apprentissage se construit.',
                'detail': f"Encore {left} réponse{'s' if left > 1 else ''} avant une première estimation."}
    if reason == 'question_inconnue':
        return {'state': 'unknown', 'text': 'Estimation indisponible pour cet exercice.'}
    return {'state': 'unavailable', 'text': 'Estimation momentanément indisponible.'}
