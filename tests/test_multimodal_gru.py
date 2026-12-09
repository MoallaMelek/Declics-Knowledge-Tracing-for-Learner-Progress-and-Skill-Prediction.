"""MultimodalGRU integration: strict loading, faithful reproduction, real-feature adapters, masks, causality, fallback.

These tests check the integration. They do not validate the network on real learners (see the real-history replay)."""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest

from axis7 import multimodal_predictor as mm
from axis7 import learning
from test_learning import env, new_learner, response_for  # noqa: F401  (env is a fixture)

REPRO = Path(__file__).resolve().parents[1] / 'runtime' / 'multimodal-gru-repro'


def H(i, exercise='intervalles', level=1, skill='intervalles', correct=True, day=0.0):
    at = f'2026-12-0{1 + int(day)}T10:{i // 60:02d}:{i % 60:02d}+00:00'
    return {'exercise': exercise, 'level': level, 'skill': skill, 'correct': correct, 'answered_at': at, 'created_at': at,
            'served': {'audio': [{'t': 0, 'd': .5, 'midi': 60}, {'t': .7, 'd': .5, 'midi': 64}]}}


def target(exercise='intervalles', level=1, skill='intervalles', served=True):
    return {'exercise': exercise, 'level': level, 'skill': skill, 'created_at': '2026-12-05T10:00:00+00:00',
            'served': {'audio': [{'t': 0, 'd': .5, 'midi': 60}, {'t': .7, 'd': .5, 'midi': 67}]} if served else None}


def test_two_checkpoints_load_strictly_with_the_reported_size():
    st = mm.load()
    assert st['status'] == 'ready', st
    assert len(st['members']) == 2 and all(sum(p.numel() for p in m.parameters()) == 23969 for m in st['members'])
    assert len(st['vocab']) == 53 and st['K'] == 9
    from axis7 import learning_catalog as cat
    keys = {f"{e['id']}@{lv['level']}" for e in cat.EXERCISES for lv in e['levels']}
    assert set(st['vocab']) <= keys   # every vocabulary entry is a real Pupitre exercise@level


@pytest.mark.skipif(not (REPRO / 'observations.csv.gz').is_file(), reason='Kaggle exports not installed (runtime/multimodal-gru-repro)')
def test_reproduces_exported_kaggle_predictions_on_test_learners():
    import pandas as pd
    st = mm.load()
    test = json.loads((REPRO / 'splits.json').read_text())['test'][:5]
    obs = pd.read_csv(REPRO / 'observations.csv.gz'); obs = obs[obs.learner.isin(test)].sort_values(['learner', 't'])
    pred = pd.read_csv(REPRO / 'predictions_seed_42.csv.gz')
    for lid, g in obs.groupby('learner'):
        rows = [{'key': r.key, 'exercise': r.exercise, 'level': int(r.level), 'cents': None, 'k': int(r.k), 'y': int(r.y),
                 'gap': r.gap, 'skill_gap': r.skill_gap, 'frequency': r.frequency,
                 'score': np.array([getattr(r, f'score_{n}') for n in ['density', 'rhythm_complexity', 'small_intervals', 'large_intervals', 'duration_cv', 'musical_difficulty', 'nuisance']], np.float32),
                 'coord': np.array([getattr(r, f'coord_{n}') for n in mm._COORD], np.float32)} for r in g.itertuples()]
        ours = mm.all_positions(rows, st['members'][0])
        exported = pred[pred.learner == lid].sort_values('t').MultimodalGRU.values
        assert np.max(np.abs(ours - exported)) < 1e-5


def test_history_only_marks_missing_coordination_with_the_trained_mask():
    mm.load()
    e = mm.estimate([H(i, correct=i % 3 != 0) for i in range(8)], target(), [])
    assert e['status'] == 'ok' and 0 < e['p'] < 1 and len(e['members']) == 2
    assert e['modalities']['coordination']['available'] is False and e['modalities']['score']['available'] is True
    rows, _ = mm.build_rows([H(i) for i in range(3)], target(served=False), [])
    enc = mm.encode(rows, mm._state['vocab'], 9)
    assert enc['extra'][-1, 17] == 0.0 and enc['extra'][-1, 18] == 0.0   # no stimulus, no coordination: both masks off


def test_coordination_only_from_strictly_earlier_analyses_and_changes_the_estimate():
    mm.load()
    hist = [H(i, 'pulsation', 1, 'pulsation') for i in range(8)]
    before = {'id': 'a1', 'at': '2026-12-03T09:00:00+00:00', 'offsets': list(np.random.default_rng(1).normal(10, 60, 40))}
    after = {'id': 'a2', 'at': '2026-12-06T09:00:00+00:00', 'offsets': list(np.random.default_rng(2).normal(0, 20, 40))}
    t = target('pulsation', 1, 'pulsation')
    with_prior = mm.estimate(hist, t, [before])
    with_future = mm.estimate(hist, t, [after])
    none = mm.estimate(hist, t, [])
    assert with_prior['modalities']['coordination']['analysis_id'] == 'a1'
    assert with_future['modalities']['coordination']['available'] is False and with_future['p'] == pytest.approx(none['p'], abs=1e-9)
    assert with_prior['p'] != pytest.approx(none['p'], abs=1e-6)


def test_out_of_training_range_coordination_is_refused_not_used():
    mm.load()
    crazy = {'id': 'x', 'at': '2026-12-03T09:00:00+00:00', 'offsets': [900.0, -950.0, 990.0, -900.0, 940.0]}
    e = mm.estimate([H(i) for i in range(6)], target(), [crazy])
    assert e['modalities']['coordination']['available'] is False and 'plage' in e['modalities']['coordination']['reason']


def test_target_outcome_and_future_rows_never_reach_the_prediction():
    mm.load()
    hist = [H(i, correct=i % 2 == 0) for i in range(10)]
    p1 = mm.estimate(hist, target(), [])['p']
    rows, _ = mm.build_rows(hist, target(), [])
    rows[-1]['y'] = 1
    assert float(np.mean(mm.forward_rows(rows))) == pytest.approx(p1, abs=1e-9)


def test_unknown_item_abstains():
    mm.load()
    e = mm.estimate([H(0)], {'exercise': 'intervalles', 'level': 9, 'skill': 'intervalles', 'created_at': '2026-12-05T10:00:00+00:00', 'served': None}, [])
    assert e['status'] == 'abstained' and e['reason'] == 'question_inconnue'


def test_questions_carry_the_multimodal_estimate_and_fall_back_to_elo(env, monkeypatch):
    client, _, db = env
    learner = new_learner(client)
    sid = client.post(f'/api/learn/learners/{learner}/sessions', json={'kind': 'ciblee', 'exercise': 'intervalles', 'level': 1}).json()['session']['id']
    item = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
    assert item['primary']['source'] == 'multimodal' and item['primary']['before']['title'].endswith('MultimodalGRU')
    with sqlite3.connect(db) as c:
        stored = c.execute('SELECT p, model FROM mm_predictions WHERE item_id=?', (item['id'],)).fetchone()
    assert stored[0] == item['primary']['p'] and stored[1].startswith('declic-multimodal-gru')
    again = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
    assert again['primary']['p'] == item['primary']['p']
    for k in range(6):
        it = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
        client.post(f"/api/learn/items/{it['id']}/answer", json={'response': response_for(db, it, True), 'response_ms': 900})
    monkeypatch.setattr(mm, 'estimate', lambda *a, **k: {'model': 'x', 'status': 'error', 'reason': 'erreur', 'p': None, 'members': None,
                                                         'history_n': 0, 'modalities': None, 'latency_ms': None})
    nxt = client.post(f'/api/learn/sessions/{sid}/next').json()['item']
    assert nxt['primary']['source'] == 'elo' and 'repli' in nxt['primary']['before']['title']


def test_collective_member_uses_only_their_own_track_and_profile():
    from axis7 import ensemble_service as ens
    mm.load()
    notes = [{'q': float(q), 'measure': '1', 'expected_s': q / 2, 'offset_ms': o, 'midi': 72}
             for q, o in enumerate([0, 150, -150, 140, -160, 0, 155, -145, 10, 150])]
    m = {'key': 'm1', 'notes': notes, 'learner': 'p1', 'summary': {'notes': 10, 'median_offset_ms': 5.0, 'mean_absolute_offset_ms': 110.0,
                                                                     'dispersion_ms': 120.0, 'within_tolerance': 0.3, 'alignment_suspect': False}}
    own = [{'id': 'm1', 'at': '2026-12-09T00:00:00+00:00', 'offsets': [n['offset_ms'] for n in notes]}]
    b = ens.member_bilan(m, [H(i, 'pulsation', 1, 'pulsation') for i in range(6)], True, {}, '2026-12-09T00:00:00+00:00', own)
    mmr = b['recommendation']['multimodal']
    assert mmr['status'] == 'ok' and mmr['modalities']['coordination']['analysis_id'] == 'm1'
    assert mmr['without_this_analysis'] is not None
    no_profile = ens.member_bilan(m, [], False, {}, '2026-12-09T00:00:00+00:00', [])
    assert no_profile['recommendation']['multimodal'] is None


def test_decisions_stay_with_the_rules_and_elo():
    assert learning.DECISION_POLICY['multimodal_decisions'] is False
