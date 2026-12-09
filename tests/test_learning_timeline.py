"""The read-only timeline used by the learner charts: same answers as the history, in order, never written."""
import sqlite3

from test_learning import env, new_learner, play  # noqa: F401  (env is a fixture)


def test_timeline_lists_every_answered_item_in_time_order_and_writes_nothing(env):
    client, clock, db = env
    learner = new_learner(client)
    s = client.post(f"/api/learn/learners/{learner}/sessions", json={'kind': 'ciblee', 'exercise': 'intervalles', 'level': 1}).json()['session']
    play(client, db, s['id'], correct=lambda i, item: i % 3 != 0, limit=5)
    dump = lambda: list(sqlite3.connect(db).iterdump())
    before = dump()
    out = client.get(f"/api/learn/learners/{learner}/timeline").json()
    assert dump() == before
    attempts = out['attempts']
    assert len(attempts) == 5
    assert [a['correct'] for a in attempts] == [False, True, True, False, True]
    assert all(a['session'] == s['id'] and a['exercise'] == 'intervalles' and a['level'] == 1 for a in attempts)
    assert [a['at'] for a in attempts] == sorted(a['at'] for a in attempts)
    assert set(out['thresholds']) == {'strength_above_chance', 'weakness_above_chance'}
    progress = client.get(f"/api/learn/learners/{learner}/progress").json()
    assert progress['totals']['answers'] == len(attempts)
    assert progress['totals']['correct'] == sum(a['correct'] for a in attempts)


def test_timeline_of_an_unknown_learner_is_refused_and_a_new_learner_is_empty(env):
    client, _, _ = env
    assert client.get('/api/learn/learners/inconnu/timeline').status_code == 404
    assert client.get(f"/api/learn/learners/{new_learner(client)}/timeline").json()['attempts'] == []
