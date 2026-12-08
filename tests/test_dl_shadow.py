"""Experimental neural estimate (shadow mode): compatibility, chronology, abstention, persistence.

These tests check plumbing and integrity. They say nothing about the validity of the network on
real learners.
"""
import json
import shutil
import sqlite3

import pytest

from axis7 import dl_shadow, learning, sim_models
from test_learning import env, new_learner, play  # noqa: F401  (env is a fixture)


@pytest.fixture()
def fresh_state(monkeypatch):
    monkeypatch.setattr(dl_shadow, '_state', {'status': 'unloaded'})


def history(n, exercise='intervalles', level=1, skill='intervalles'):
    return [{'exercise': exercise, 'level': level, 'skill': skill, 'correct': i % 3 != 0, 'cents': None,
             'answered_at': f'2026-12-01T10:{i // 60:02d}:{i % 60:02d}+00:00'} for i in range(n)]


def ask(h, exercise='intervalles', level=1, skill='intervalles'):
    return dl_shadow.estimate(h, exercise, level, skill, None, '2026-12-02T10:00:00+00:00', wait=True)


def test_five_verified_members_load_with_a_shared_vocabulary(fresh_state):
    state = dl_shadow.load()
    assert state['status'] == 'ready'
    assert len(state['members']) == 5 and len(set(state['member_sha256'])) == 5
    assert 'intervalles@1' in state['vocabulary']
    assert state['version'].startswith('declic-gru-a1x5-')


def test_estimate_is_the_mean_of_the_five_networks(fresh_state):
    e = ask(history(12))
    assert e['status'] == 'ok' and len(e['members']) == 5
    assert e['p'] == pytest.approx(sum(e['members']) / 5)
    assert e['p_min'] == min(e['members']) <= e['p'] <= e['p_max'] == max(e['members'])
    assert e['history_n'] == 12 and e['item_key'] == 'intervalles@1'
    # A network, not the product formula: the history order matters, not only the success counts.
    assert ask(list(reversed(history(12))))['p'] != pytest.approx(e['p'], abs=1e-9)


def test_neither_the_outcome_of_the_target_nor_later_rows_reach_the_forecast(fresh_state):
    state = dl_shadow.load()
    model, cfg = state['members'][0]
    rows = [{'key': 'intervalles@1', 'answered_at': str(i), 'skill': 'intervalles', 'y': i % 2} for i in range(150)]
    reference = sim_models.predict_gru(model, cfg, rows)
    for position in (7, 64, 130):  # inside a window and across the context boundary
        changed = [dict(r) for r in rows]
        changed[position]['y'] = 1 - changed[position]['y']
        for later in changed[position + 1:]:
            later['y'] = 1 - later['y']
        assert sim_models.predict_gru(model, cfg, changed)[position] == pytest.approx(reference[position], abs=1e-6)
        assert sim_models.predict_gru(model, cfg, rows[:position + 1])[position] == pytest.approx(reference[position], abs=1e-6)


def test_fast_path_matches_the_study_code_for_every_member_and_length(fresh_state):
    members = dl_shadow.load()['members']
    keys = ['intervalles@1', 'rythme-echo@1', 'hauteur-seuil@1@c6', 'melodies@5', 'lecture@2']
    skills = ['intervalles', 'rythme', 'hauteur', 'memoire', 'lecture']
    rows = [{'key': keys[i % 5], 'answered_at': str(i), 'skill': skills[i % 5], 'y': int(i % 7 != 0)} for i in range(200)]
    for length in (2, 6, 63, 64, 65, 126, 127, 128, 200):
        expected = [sim_models.predict_gru(model, cfg, rows[:length])[-1] for model, cfg in members]
        assert sim_models.predict_next(members, rows[:length]) == pytest.approx(expected, abs=1e-6), length


def test_abstains_on_short_history_and_unknown_question(fresh_state):
    short = ask(history(4))
    assert (short['status'], short['reason'], short['p']) == ('abstained', 'historique_court', None)
    unknown = ask(history(12), exercise='melodies', level=9, skill='memoire')
    assert (unknown['status'], unknown['reason'], unknown['p']) == ('abstained', 'question_inconnue', None)


def test_tampered_or_missing_weights_are_refused_before_loading(fresh_state, tmp_path, monkeypatch):
    for name in dl_shadow.MEMBERS:
        shutil.copytree(dl_shadow.MODEL_ROOT / name, tmp_path / name)
    with open(tmp_path / 'A1-fold3' / 'model.pt', 'ab') as handle:
        handle.write(b'x')
    monkeypatch.setattr(dl_shadow, 'MODEL_ROOT', tmp_path)
    monkeypatch.setattr(sim_models, 'load_gru', lambda folder: pytest.fail('weights unpickled before verification'))
    assert ask(history(12))['reason'] == 'modele_non_verifie'
    monkeypatch.setattr(dl_shadow, '_state', {'status': 'unloaded'})
    (tmp_path / 'A1-fold0' / 'model.pt').unlink()
    assert ask(history(12))['reason'] == 'modele_absent'


def test_forecasts_are_stored_before_the_answer_and_never_change_the_session(env, fresh_state):
    client, _, db = env
    dl_shadow.load()
    learner = new_learner(client)
    sid = client.post(f'/api/learn/learners/{learner}/sessions',
                      json={'kind': 'ciblee', 'exercise': 'intervalles', 'level': 1}).json()['session']['id']
    results = play(client, db, sid, correct=lambda i, item: i % 4 != 1)
    statuses = [r['neural']['status'] for r in results]
    assert statuses[:5] == ['abstained'] * 5 and statuses[5:] == ['ok'] * (len(results) - 5)
    assert all(r['neural']['reason'] == 'historique_court' for r in results[:5])
    with sqlite3.connect(db) as c:
        rows = c.execute('''SELECT d.computed_at, i.created_at, i.answered_at, i.prediction, d.history_n, i.seq
                              FROM dl_predictions d JOIN items i ON i.id=d.item_id ORDER BY i.seq''').fetchall()
    assert len(rows) == len(results)
    for computed, created, answered, reference, history_n, seq in rows:
        assert created <= computed < answered and history_n == seq
        assert json.loads(reference)['model'] == 'declic-elo-v1'  # the product still runs its formula
    view = client.get(f'/api/learn/learners/{learner}/neural').json()
    assert view['forecasts'] == len(results) - 5
    assert view['comparison'] is None or view['comparison']['n'] <= view['forecasts']
    assert view['model']['influence'].startswith('Aucune')
    export = client.get(f'/api/learn/learners/{learner}/export').json()
    assert export['attempts'][-1]['neural_shadow']['status'] == 'ok'
    assert client.delete(f'/api/learn/learners/{learner}').status_code == 200
    with sqlite3.connect(db) as c:
        assert c.execute('SELECT COUNT(*) FROM dl_predictions').fetchone()[0] == 0


def test_a_broken_network_never_blocks_a_question(env, fresh_state, monkeypatch):
    client, _, db = env
    learner = new_learner(client)
    sid = client.post(f'/api/learn/learners/{learner}/sessions',
                      json={'kind': 'ciblee', 'exercise': 'intervalles', 'level': 1}).json()['session']['id']

    def boom(*args, **kwargs):
        raise RuntimeError('network broken')
    monkeypatch.setattr(dl_shadow, 'estimate', boom)
    results = play(client, db, sid, limit=3)
    assert len(results) == 3 and all(r['neural'] is None for r in results)


def test_learning_engine_does_not_import_torch_for_the_shadow_module():
    source = (dl_shadow.__file__)
    top = open(source, encoding='utf-8').read().split('def ')[0]
    assert 'import torch' not in top and 'sim_models' not in top
