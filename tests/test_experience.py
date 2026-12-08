"""Learner experience: neural estimate shown before the answer, frozen, logged, and recalled after it.

Plumbing and honesty checks only. They say nothing about the validity of the network on real learners.
"""
import re
import sqlite3

import pytest

from axis7 import coaching, dl_shadow, learning
from test_dl_shadow import fresh_state  # noqa: F401  (fixture)
from test_learning import env, new_learner, response_for  # noqa: F401  (env is a fixture)

PCT = re.compile(r'\d+ %')


def targeted(client, learner, exercise='intervalles', level=1):
    return client.post(f'/api/learn/learners/{learner}/sessions', json={'kind': 'ciblee', 'exercise': exercise, 'level': level}).json()['session']['id']


def step(client, db, sid, correct, shown=True):
    item = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
    r = client.post(f"/api/learn/items/{item['id']}/answer",
                    json={'response': response_for(db, item, correct), 'response_ms': 1200, 'estimate_shown': shown}).json()
    return item, r


def test_estimate_comes_with_the_question_and_never_changes_before_the_answer(env, fresh_state):
    client, _, db = env
    dl_shadow.load()
    learner = new_learner(client)
    sid = targeted(client, learner)
    for i in range(6):
        step(client, db, sid, i % 2 == 0)
    first = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
    assert first['neural']['status'] == 'ok' and first['neural']['before']['state'] == 'ok'
    # Reload (same open item): same figure, read from the database, not recomputed.
    again = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
    session_view = client.get(f'/api/learn/sessions/{sid}').json()['current_item']
    assert again['id'] == first['id'] and again['neural']['p'] == first['neural']['p'] == session_view['neural']['p']
    with sqlite3.connect(db) as c:
        stored = c.execute('SELECT p, history_n FROM dl_predictions WHERE item_id=?', (first['id'],)).fetchone()
    assert stored == (first['neural']['p'], 6)
    assert coaching.pct(stored[0]) in first['neural']['before']['text']


def test_short_history_and_unknown_questions_get_plain_words_not_figures(env, fresh_state):
    client, _, db = env
    dl_shadow.load()
    learner = new_learner(client)
    sid = targeted(client, learner)
    item = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
    before = item['neural']['before']
    assert before['state'] == 'building' and before['text'] == 'Ton profil d’apprentissage se construit.'
    assert 'Encore 5 réponses' in before['detail'] and not PCT.search(before['text'])
    assert coaching.before_text({'status': 'abstained', 'reason': 'question_inconnue'}, 9, 5)['text'] == 'Estimation indisponible pour cet exercice.'
    assert coaching.before_text(None, 0, 5)['state'] == 'unavailable'


def test_exposure_is_recorded_and_the_message_recalls_only_a_displayed_estimate(env, fresh_state):
    client, _, db = env
    dl_shadow.load()
    learner = new_learner(client)
    sid = targeted(client, learner)
    for i in range(5):
        _, r = step(client, db, sid, True, shown=True)       # abstained: a claimed exposure is not recorded as one
        assert not r['result']['coach']['estimate_used'] and not PCT.search(r['result']['coach']['text'])
    shown_item, shown = step(client, db, sid, True, shown=True)
    hidden_item, hidden = step(client, db, sid, False, shown=False)
    assert shown['result']['coach']['estimate_used'] and coaching.pct(shown['neural']['p']) in shown['result']['coach']['text']
    assert not hidden['result']['coach']['estimate_used'] and not PCT.search(hidden['result']['coach']['text'])
    with sqlite3.connect(db) as c:
        flags = dict(c.execute('SELECT item_id, shown_before FROM dl_predictions').fetchall())
    assert flags[shown_item['id']] == 1 and flags[hidden_item['id']] == 0
    assert sorted(v for k, v in flags.items() if k not in (shown_item['id'], hidden_item['id'])) == [0] * 5
    # The message is stored with the result: a repeated submission returns the same words.
    again = client.post(f"/api/learn/items/{shown_item['id']}/answer",
                        json={'response': response_for(db, shown_item, True), 'response_ms': 1200, 'estimate_shown': True}).json()
    assert again['idempotent'] and again['result']['coach'] == shown['result']['coach']


def test_new_answers_really_enter_the_next_forecast(env, fresh_state):
    """Two learners with the same first answers, then opposite answers: the inputs differ, so may the outputs."""
    client, _, db = env
    dl_shadow.load()
    a, b = new_learner(client, 'A'), new_learner(client, 'B')
    sa, sb = targeted(client, a), targeted(client, b)
    pattern = [True, False, True, True, False]
    for ok in pattern:
        step(client, db, sa, ok)
        step(client, db, sb, ok)
    for _ in range(3):
        step(client, db, sa, True)
        step(client, db, sb, False)
    na = client.post(f'/api/learn/sessions/{sa}/next').json()['item']
    nb = client.post(f'/api/learn/sessions/{sb}/next').json()['item']
    assert na['neural']['history_n'] == nb['neural']['history_n'] == 8
    with learning.connect() as conn:
        ha, hb = learning._history(conn, a), learning._history(conn, b)
    assert [h['correct'] for h in ha][-3:] == [True] * 3 and [h['correct'] for h in hb][-3:] == [False] * 3
    # The stored figure is exactly the network output on the updated history (no smoothing, no noise).
    for item, hist in ((na, ha), (nb, hb)):
        with sqlite3.connect(db) as c:
            created = c.execute('SELECT created_at FROM items WHERE id=?', (item['id'],)).fetchone()[0]
        e = dl_shadow.estimate(hist, item['exercise'], item['level'], item['skill'], None, created, wait=True)
        assert e['p'] == pytest.approx(item['neural']['p'], abs=1e-9)
    assert na['neural']['p'] > nb['neural']['p']


def test_coaching_never_calls_one_success_progress_nor_blames_the_learner_for_a_model_miss():
    est = {'status': 'ok', 'p': 0.86}
    ko = coaching.message('item-x', False, est, True, [True, True])
    assert ko['key'] == 'ko_high' and '86 %' in ko['text']
    for variants in coaching.MAIN.values():
        for v in variants:
            assert not re.search(r'faible|nul|mauvais|progress', v, re.I)
    first = coaching.message('item-y', True, est, True, [])
    assert first['context_key'] == 'first'
    back = coaching.message('item-z', True, est, True, [True, False])
    assert back['context_key'] == 'back'
    streak = coaching.message('item-w', True, est, True, [False, True, True])
    assert streak['context_key'] == 'streak_ok' and '3' in streak['context']
    assert coaching.message('item-w', True, est, True, [False, True, True]) == streak   # deterministic
    hidden = coaching.message('item-v', True, est, False, [])
    assert hidden['p'] is None and not PCT.search(hidden['text'])
