"""Jouer ensemble: aggregation rules (controlled offsets, NOT GraphNet), refusals and isolation through the API.

The controlled-offset cases test the arithmetic and the wording only. The real GraphNet behaviour on real recordings
is checked separately on URMP takes (Desktop DECLIC-DEMO, outils/), not here.
"""
import base64
import io

import numpy as np
import pytest
import soundfile as sf

from axis7 import ensemble_service as ens
from test_learning import env, new_learner  # noqa: F401  (env is a fixture)


def member(key, offsets, positions=None, within=1.0, median=None):
    positions = positions or [float(i) for i in range(len(offsets))]
    notes = [{'q': q, 'measure': str(int(q // 4) + 1), 'expected_s': q / 2, 'offset_ms': o, 'midi': 72} for q, o in zip(positions, offsets)]
    return {'key': key, 'label': key, 'notes': notes,
            'summary': {'within_tolerance': within, 'median_offset_ms': float(np.median(offsets)) if median is None else median}}


def test_A_perfectly_synchronised_ensemble_has_no_spread():
    m = [member('m1', [10] * 12), member('m2', [10] * 12), member('m3', [10] * 12)]
    events, metrics, rel = ens.aggregate(m, 12)
    assert metrics['common_attacks'] == 12 and metrics['coverage'] == 1.0
    assert metrics['spread_median_ms'] == 0 and metrics['within_tolerance'] == 1.0
    assert ens.conclusion(metrics, rel, {k: k for k in rel})['code'] == 'synchronise'
    assert all(p['synchronised'] for p in metrics['team_criterion_pairs'])


def test_B_collective_delay_is_not_confused_with_bad_synchronisation():
    m = [member('m1', [120] * 12), member('m2', [120] * 12)]
    _, metrics, rel = ens.aggregate(m, 12)
    assert metrics['spread_median_ms'] == 0 and metrics['group_offset_ms'] == 120
    c = ens.conclusion(metrics, rel, {k: k for k in rel})
    assert c['code'] == 'ensemble_decale' and 'en retard' in c['text'] and 'bien ensemble' in c['text']
    assert not any(r['significant'] for r in rel.values())


def test_C_one_late_musician_is_detected_relative_to_the_others():
    m = [member('m1', [0] * 12), member('m2', [5] * 12), member('m3', [110] * 12)]
    _, metrics, rel = ens.aggregate(m, 12)
    assert rel['m3']['significant'] and rel['m3']['median_ms'] > 100
    assert not rel['m1']['significant'] and not rel['m2']['significant']
    c = ens.conclusion(metrics, rel, {'m1': 'Violon', 'm2': 'Alto', 'm3': 'Flûte'})
    assert c['code'] == 'ecarts' and 'Flûte joue en général après' in c['text'] and 'Violon joue' not in c['text']


def test_D_no_comparable_attacks_means_abstention():
    m = [member('m1', [0] * 10, [float(i) for i in range(10)]), member('m2', [0] * 10, [i + 0.5 for i in range(10)])]
    events, metrics, rel = ens.aggregate(m, 0)
    assert events == [] and 'abstention' in metrics
    assert ens.conclusion(metrics, rel, {})['code'] == 'abstention'


def test_attacks_are_matched_by_score_position_never_by_index():
    # m2 has an extra note at the start: by index every pair would be wrong; by position they coincide.
    m1 = member('m1', [0.0] * 8, [float(i) for i in range(1, 9)])
    m2 = member('m2', [999.0] + [0.0] * 8, [0.5] + [float(i) for i in range(1, 9)])
    events, metrics, _ = ens.aggregate([m1, m2], 8)
    assert [e['q'] for e in events] == [float(i) for i in range(1, 9)]
    assert all(e['spread_ms'] == 0 for e in events)


def test_F_events_played_by_a_single_member_are_not_compared_and_missing_notes_lower_coverage():
    m1 = member('m1', [0.0] * 10)
    m2 = member('m2', [40.0] * 6)          # stopped early: 4 attacks have nobody to compare with
    events, metrics, _ = ens.aggregate([m1, m2], 10)
    assert metrics['common_attacks'] == 6 and metrics['coverage'] == 0.6
    assert all(e['members'] == 2 for e in events)


def test_G_member_without_profile_gets_no_personal_estimate():
    notes = member('m1', [0, 150, -150, 140, -160, 0, 155, -145, 10, 150])['notes']
    m = {'key': 'm1', 'notes': notes, 'summary': {'notes': 10, 'median_offset_ms': 5.0, 'mean_absolute_offset_ms': 110.0,
                                                   'dispersion_ms': 120.0, 'within_tolerance': 0.3, 'alignment_suspect': False}}
    b = ens.member_bilan(m, [], False, {}, '2026-12-09T00:00:00+00:00')
    assert b['recommendation']['general'] is True
    assert b['recommendation']['formula'] is None and b['recommendation']['neural'] is None
    assert b['history_note'] is None and b['profile'] is False


# ---------------------------------------------------------------- API (refused before any inference)
SCORE = b'''<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1"><part-list>
<score-part id="P1"><part-name>Violon</part-name></score-part><score-part id="P2"><part-name>Alto</part-name></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
<note><pitch><step>A</step><octave>4</octave></pitch><duration>1</duration></note><note><pitch><step>B</step><octave>4</octave></pitch><duration>1</duration></note>
<note><pitch><step>C</step><octave>5</octave></pitch><duration>1</duration></note><note><pitch><step>D</step><octave>5</octave></pitch><duration>1</duration></note></measure></part>
<part id="P2"><measure number="1"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
<note><pitch><step>D</step><octave>4</octave></pitch><duration>1</duration></note><note><pitch><step>E</step><octave>4</octave></pitch><duration>1</duration></note>
<note><pitch><step>F</step><octave>4</octave></pitch><duration>1</duration></note><note><pitch><step>G</step><octave>4</octave></pitch><duration>1</duration></note></measure></part>
</score-partwise>'''


def wav(seconds, freq=440.0):
    t = np.arange(int(16000 * seconds)) / 16000
    buf = io.BytesIO(); sf.write(buf, (0.3 * np.sin(2 * np.pi * freq * t)).astype('float32'), 16000, format='WAV', subtype='PCM_16')
    return base64.b64encode(buf.getvalue()).decode()


def body(owner, members, **kw):
    return {'owner': owner, 'piece': 'Essai', 'reference_name': 'duo.musicxml', 'reference_b64': base64.b64encode(SCORE).decode(),
            'tempo_bpm': 60, 'start_s': 0.5, 'confirmed': True, 'members': members, **kw}


def test_refusals_without_any_result(env):
    client, _, _ = env
    owner = new_learner(client)
    a, b = wav(6, 440), wav(6, 330)
    m = lambda name, inst, part, audio, **k: {'name': name, 'instrument': inst, 'part': part, 'audio_b64': audio, **k}
    cases = [
        (body(owner, [m('A', 'violon', 'P1', a), m('B', 'alto', 'P2', b)], confirmed=False), 'confirmation'),
        (body(owner, [m('A', 'voix', 'P1', a), m('B', 'alto', 'P2', b)]), 'hors_domaine'),
        (body(owner, [m('A', 'violon', 'P1', a), m('B', 'alto', 'P1', b)]), 'partie'),
        (body(owner, [m('A', 'violon', 'P1', a, learner=owner), m('B', 'alto', 'P2', b, learner=owner)]), 'profil'),
        (body(owner, [m('A', 'violon', 'P1', a), m('B', 'alto', 'P2', a)]), 'doublon'),
        (body(owner, [m('A', 'violon', 'P1', a), m('B', 'alto', 'P2', wav(9, 330))]), 'meme_prise'),
        (body(owner, [m('A', 'violon', 'P1', a), m('B', 'alto', 'P9', b)]), 'partie'),
    ]
    for payload, code in cases:
        r = client.post('/api/ensemble/analyses', json=payload)
        if r.status_code == 422 and r.json()['detail']['code'] == 'lecteur_indisponible':
            pytest.skip('OMR symbolic readers absent (outside git)')
        assert r.status_code == 422, (code, r.text)
        assert r.json()['detail']['code'] == code, (code, r.json())
    assert client.get(f'/api/ensemble/learners/{owner}/analyses').json()['analyses'] == []
    unknown = client.post('/api/ensemble/analyses', json=body(owner, [m('A', 'violon', 'P1', a, learner='apprenant-inconnu'), m('B', 'alto', 'P2', b)]))
    assert unknown.status_code == 404


def test_E_analyses_are_isolated_by_owner(env):
    client, _, _ = env
    a, b = new_learner(client, 'A'), new_learner(client, 'B')
    assert client.get(f'/api/ensemble/learners/{a}/analyses').json()['analyses'] == []
    assert client.get(f'/api/ensemble/learners/{b}/analyses/ens-inexistant').status_code == 404
    assert client.delete(f'/api/ensemble/learners/{b}/analyses/ens-inexistant').status_code == 404


def test_common_clock_keeps_the_written_distance_between_parts():
    from axis7 import coordination_service as coord
    try:
        score = coord.read_score('duo.musicxml', SCORE)
    except coord.Refused:
        pytest.skip('OMR symbolic readers absent (outside git)')
    exp = ens.common_expected(score, ['P1', 'P2'], 60, 0.5)
    assert [n['t'] for n in exp['P1']] == [0.5, 1.5, 2.5, 3.5] == [n['t'] for n in exp['P2']]
    assert exp['P1'][0]['q'] == exp['P2'][0]['q']


def test_duo_states_the_relation_once_without_a_culprit():
    m = [member('m1', [0] * 12), member('m2', [100] * 12)]
    _, metrics, rel = ens.aggregate(m, 12)
    c = ens.conclusion(metrics, rel, {'m1': 'Flûte', 'm2': 'Clarinette'})
    assert c['text'].count('joue en général après') == 1 and 'Clarinette joue en général après Flûte' in c['text']
    assert 'lequel des deux' in c['text']
