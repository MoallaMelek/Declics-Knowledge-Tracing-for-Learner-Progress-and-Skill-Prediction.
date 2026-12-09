"""declic-fusion-v1: controlled proofs that score and coordination change the joint report, causality, persistence,
abstention when a modality is missing or unreliable. These are proofs of operation, not of scientific improvement."""
import base64

import pytest

from axis7 import coordination_service as coord, fusion
from test_coordination_service import wav
from test_learning import env, new_learner  # noqa: F401  (env is a fixture)

CUT = '2026-10-20T10:00:00+00:00'


def melody(n=16, gap=0.5, leaps=()):
    """Regular melody; `leaps` are note indices reached by a leap of a sixth."""
    notes, midi = [], 72
    for i in range(n):
        midi = midi + (9 if i in leaps and midi < 80 else -9 if i in leaps else (1 if i % 2 else -1))
        notes.append({'expected_s': round(1.0 + i * gap, 3), 'midi': midi})
    return notes


def take(notes, offsets, created=CUT, aid='a1', attempt=1):
    rows = [dict(n, offset_ms=o) for n, o in zip(notes, offsets)]
    summary = coord.summarize(offsets)
    return {'id': aid, 'learner': 'L', 'created_at': created, 'attempt': attempt, 'notes': rows, 'summary': summary,
            'reference': {'kind': 'partition'}}


def test_same_offsets_different_score_change_the_focus():
    leaps = (3, 6, 9, 12)
    notes = melody(leaps=leaps)
    offsets = [120.0 if i in leaps else 5.0 for i in range(16)]
    with_leaps = fusion.build(take(notes, offsets), [], [])
    assert with_leaps['focus']['code'] == 'sauts'
    assert with_leaps['recommendation']['exercise'] == 'intervalles'
    # Same timing errors, but the score has no leap: the weakness can no longer be attributed to leaps.
    flat = fusion.build(take(melody(), offsets), [], [])
    assert flat['focus']['code'] != 'sauts'
    assert not any(c['flag'] for c in flat['cross'] if c['category'] == 'sauts')


def test_same_score_different_coordination_changes_the_focus():
    notes = melody()
    assert fusion.build(take(notes, [4.0] * 16), [], [])['focus']['code'] == 'solide'
    late = fusion.build(take(notes, [90.0 + (i % 3) for i in range(16)]), [], [])
    assert late['focus']['code'] == 'retard' and late['recommendation']['exercise'] == 'pulsation'
    early = fusion.build(take(notes, [-90.0 - (i % 3) for i in range(16)]), [], [])
    assert early['focus']['code'] == 'avance'


def test_differences_within_model_error_are_not_reported():
    leaps = (3, 6, 9, 12)
    offsets = [30.0 if i in leaps else 10.0 for i in range(16)]   # 20 ms apart < 25 ms model error
    report = fusion.build(take(melody(leaps=leaps), offsets), [], [])
    assert report['focus']['code'] == 'solide'


def test_take_history_gives_a_trend_only_beyond_model_error():
    notes = melody()
    first = take(notes, [150.0] * 16, created='2026-10-20T09:00:00+00:00', aid='a0')
    better = fusion.build(take(notes, [60.0] * 16, attempt=2), [first], [])
    assert better['trend']['verdict'] == 'progrès' and better['modalities']['essais_precedents']['count'] == 1
    same = fusion.build(take(notes, [140.0] * 16, attempt=2), [first], [])
    assert same['trend']['verdict'] == 'stable'


def test_future_information_is_refused():
    notes = melody()
    later = take(notes, [10.0] * 16, created='2026-10-20T11:00:00+00:00', aid='a9')
    with pytest.raises(AssertionError):
        fusion.build(take(notes, [10.0] * 16), [later], [])
    with pytest.raises(AssertionError):
        fusion.build(take(notes, [10.0] * 16), [], [{'answered_at': '2026-10-20T11:00:00+00:00'}])


def test_abstentions_are_explicit():
    notes = melody()
    suspect = take(notes, [900.0] * 16)
    assert suspect['summary']['alignment_suspect']
    r = fusion.build(suspect, [], [])
    assert r['focus']['code'] == 'abstention' and r['recommendation'] is None
    short = fusion.build(take(notes[:5], [10.0] * 5), [], [])
    assert short['focus']['code'] == 'abstention'
    assert r['modalities']['partition_optique']['status'] == 'absente'
    assert 'pas un réseau entraîné' in r['validation']


def body(learner, offsets_start=0.5):
    notes = [[offsets_start + i * 0.5, 72 + (i % 2)] for i in range(10)]
    return {'learner': learner, 'instrument': 'flute', 'piece': 'Gamme test', 'audio_b64': base64.b64encode(wav()).decode(),
            'notes': notes, 'confirmed': True}


def fake_analyze(offset):
    def run(audio, instrument, notes):
        rows = [{'expected_s': t, 'midi': m, 'offset_ms': offset + (i % 2)} for i, (t, m) in enumerate(notes)]
        return {'notes': rows, 'summary': coord.summarize([r['offset_ms'] for r in rows]), 'notes_after_end': 0,
                'audio': {'sha256': 'x', 'seconds': 6.0, 'sample_rate': 16000}, 'model_sha256': 'test-double'}
    return run


def test_report_is_persisted_causal_exported_and_deleted(env, monkeypatch):
    client, clock, db = env
    learner = new_learner(client)
    before = client.get(f'/api/learn/learners/{learner}').json()
    monkeypatch.setattr(coord, 'analyze', fake_analyze(150.0))
    first = client.post('/api/coordination/analyses', json=body(learner)).json()
    assert first['fusion']['focus']['code'] == 'retard'
    assert first['fusion']['modalities']['essais_precedents']['status'] == 'absents'
    clock.jump(minutes=5)
    monkeypatch.setattr(coord, 'analyze', fake_analyze(40.0))
    second = client.post('/api/coordination/analyses', json=body(learner)).json()
    assert second['fusion']['trend']['verdict'] == 'progrès'
    assert second['fusion']['cutoff'] == second['created_at']
    # Persistence: the stored report is returned unchanged.
    again = client.get(f"/api/coordination/learners/{learner}/analyses/{second['id']}").json()
    assert again['fusion'] == second['fusion']
    # The first report does not see the later take.
    old = client.get(f"/api/coordination/learners/{learner}/analyses/{first['id']}").json()
    assert old['fusion']['trend'] is None
    export = client.get(f'/api/learn/learners/{learner}/export').json()
    assert len(export['fusion_reports']['reports']) == 2
    # Mastery and sessions are untouched.
    after = client.get(f'/api/learn/learners/{learner}').json()
    assert before.get('mastery') == after.get('mastery')
    assert client.delete(f"/api/coordination/learners/{learner}/analyses/{first['id']}").status_code == 200
    export = client.get(f'/api/learn/learners/{learner}/export').json()
    assert len(export['fusion_reports']['reports']) == 1


def test_a_failing_fusion_never_blocks_the_analysis(env, monkeypatch):
    client, *_ = env
    learner = new_learner(client)
    monkeypatch.setattr(coord, 'analyze', fake_analyze(10.0))
    monkeypatch.setattr(fusion, 'compute', lambda conn, row: 1 / 0)
    r = client.post('/api/coordination/analyses', json=body(learner))
    assert r.status_code == 200 and r.json()['fusion'] is None
