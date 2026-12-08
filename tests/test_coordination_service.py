"""Coordination of a user recording linked to a learner: validation, inference, persistence.

Inference tests run only when the colleague's verified runtime assets are present.
"""
import base64
import io
import json
import sqlite3
import wave

import numpy as np
import pytest

from axis7 import coordination_service as coord, scientific_integration as science
from test_learning import env, new_learner  # noqa: F401  (env is a fixture)

ASSETS = science.coordination_status().get('executable', False)
needs_assets = pytest.mark.skipif(not ASSETS, reason='colleague coordination assets absent (outside git)')


def wav(seconds=6.0, sr=16000, tones=((0.5, 76), (1.5, 77), (2.5, 79), (3.5, 81), (4.5, 79))):
    """Decaying sine tones: enough to exercise the pipeline, not to judge the network."""
    t = np.arange(int(seconds * sr)) / sr
    x = np.zeros_like(t)
    for onset, midi in tones:
        on = (t >= onset) & (t < onset + .6)
        x[on] += .4 * np.sin(2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * (t[on] - onset)) * np.exp(-3 * (t[on] - onset))
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype('<i2').tobytes())
    return buffer.getvalue()


def body(learner, **extra):
    b = {'learner': learner, 'instrument': 'flute', 'piece': 'Gamme test', 'audio_b64': base64.b64encode(wav()).decode(),
         'notes': [[0.5, 76], [1.5, 77], [2.5, 79], [3.5, 81], [4.5, 79]], 'confirmed': True}
    return b | extra


def test_windows_cover_every_note_once():
    notes = [(0.2 + i * 0.45, 76) for i in range(30)]
    sr = 16000
    frames = int(14.0 * sr)
    seen = []
    for start, chunk in coord.windows(notes, frames, sr):
        assert 0 <= start <= 14.0 - 4.0 + 1e-9
        assert all(0 <= t - start <= 4.0 for t, _ in chunk)
        seen += chunk
    assert seen == notes


@pytest.mark.parametrize('change,code', [
    ({'instrument': 'piano'}, 'hors_domaine'),
    ({'confirmed': False}, 'confirmation'),
    ({'audio_b64': base64.b64encode(wav(seconds=3.0)).decode()}, 'duree'),
    ({'audio_b64': base64.b64encode(wav(sr=8000)).decode()}, 'frequence'),
    ({'audio_b64': base64.b64encode(wav(tones=())).decode()}, 'silence'),
    ({'audio_b64': base64.b64encode(b'not audio at all').decode()}, 'format'),
    ({'notes': [[1.0, 76], [1.0, 79]]}, 'polyphonie'),
    ({'notes': [[1.0, 30]]}, 'tessiture'),
    ({'notes': [[30.0, 76]]}, 'alignement'),
    ({'notes': None}, 'reference'),
])
def test_incompatible_inputs_are_refused_and_nothing_is_stored(env, change, code):
    client, _, db = env
    learner = new_learner(client)
    r = client.post('/api/coordination/analyses', json=body(learner, **change))
    assert r.status_code == 422, r.text
    assert r.json()['detail']['code'] == code
    with sqlite3.connect(db) as c:
        assert c.execute('SELECT COUNT(*) FROM coordination_analyses').fetchone()[0] == 0


def test_unknown_learner_is_refused(env):
    client, *_ = env
    assert client.post('/api/coordination/analyses', json=body('apprenant-inconnu')).status_code == 404


@needs_assets
def test_analysis_is_measured_stored_exported_and_deleted_with_the_learner(env):
    client, _, db = env
    learner = new_learner(client)
    before = client.get(f'/api/learn/learners/{learner}').json()
    first = client.post('/api/coordination/analyses', json=body(learner)).json()
    assert [n['midi'] for n in first['notes']] == [76, 77, 79, 81, 79]
    assert all(np.isfinite(n['offset_ms']) for n in first['notes'])
    assert first['summary']['notes'] == 5 and first['summary']['tolerance_ms'] == 80
    second = client.post('/api/coordination/analyses', json=body(learner)).json()
    assert (first['attempt'], second['attempt']) == (1, 2)
    assert second['notes'] == first['notes']  # deterministic inference
    listed = client.get(f'/api/coordination/learners/{learner}/analyses').json()['analyses']
    assert [a['id'] for a in listed] == [second['id'], first['id']]
    export = client.get(f'/api/learn/learners/{learner}/export').json()
    assert len(export['coordination_features']['takes']) == 2
    assert export['coordination_features']['takes'][0]['features']['notes'] == 5
    after = client.get(f'/api/learn/learners/{learner}').json()
    assert after == before  # no skill, mastery or session derived from a measurement
    other = new_learner(client)
    assert client.get(f'/api/coordination/learners/{other}/analyses/{first["id"]}').status_code == 404
    assert client.delete(f'/api/coordination/learners/{other}/analyses/{first["id"]}').status_code == 404
    got = client.get(f'/api/coordination/learners/{learner}/analyses/{first["id"]}').json()
    assert got['notes'] == first['notes'] and got['reference']['kind'] == 'liste'
    assert client.delete(f'/api/coordination/learners/{learner}/analyses/{first["id"]}').json() == {'deleted': True}
    assert len(client.get(f'/api/coordination/learners/{learner}/analyses').json()['analyses']) == 1
    client.delete(f'/api/learn/learners/{learner}')
    with sqlite3.connect(db) as c:
        assert c.execute('SELECT COUNT(*) FROM coordination_analyses').fetchone()[0] == 0


def score_xml():
    notes = ''.join(f'<note><pitch><step>{s}</step><octave>5</octave></pitch><duration>1</duration><type>quarter</type></note>'
                    for s in ('E', 'F', 'G', 'A'))
    return ('<?xml version="1.0" encoding="UTF-8"?><score-partwise version="3.1"><part-list><score-part id="P1">'
            '<part-name>Flute</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes>'
            '<divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line>'
            f'</clef></attributes>{notes}</measure></part></score-partwise>').encode()


def test_parts_of_a_score_are_listed_before_any_recording_is_sent(env):
    client, *_ = env
    r = client.post('/api/coordination/reference', json={'reference_name': 'gamme.musicxml', 'reference_b64': base64.b64encode(score_xml()).decode()})
    if r.status_code == 422 and r.json()['detail']['code'] == 'lecteur_indisponible':
        pytest.skip('OMR symbolic readers absent (outside git)')
    assert r.status_code == 200, r.text
    assert r.json()['parts'] == [{'id': 'P1', 'name': 'Flute', 'notes': 4, 'lowest': 76, 'highest': 81}]
    bad = client.post('/api/coordination/reference', json={'reference_name': 'scan.png', 'reference_b64': base64.b64encode(b'png').decode()})
    assert bad.status_code == 422 and bad.json()['detail']['code'] == 'reference'


@needs_assets
def test_a_score_file_is_read_by_the_omr_symbolic_reader(env):
    client, _, _ = env
    learner = new_learner(client)
    xml = score_xml()
    r = client.post('/api/coordination/analyses', json=body(learner, notes=None, reference_name='gamme.musicxml',
                                                           reference_b64=base64.b64encode(xml).decode(), tempo_bpm=60, start_s=0.5))
    assert r.status_code == 200, r.text
    got = r.json()
    assert [n['expected_s'] for n in got['notes']] == [0.5, 1.5, 2.5, 3.5]
    assert [n['midi'] for n in got['notes']] == [76, 77, 79, 81]
    assert got['reference']['kind'] == 'partition' and got['reference']['part']
