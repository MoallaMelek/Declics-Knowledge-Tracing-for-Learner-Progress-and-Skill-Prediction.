from pathlib import Path
import copy,json
import numpy as np
import pytest
from fastapi.testclient import TestClient
from axis7.server import app
from axis7.multimodal import api

client=TestClient(app)


@pytest.fixture(autouse=True)
def prepared_data():
    root,run=api.paths()
    if not (root/'dataset.json').exists() or not (run/'summary.json').exists():pytest.skip('Run the real prepared-data experiment first')


def test_overview_reports_measured_experiments_and_blocks_unavailable_producer():
    r=client.get('/api/multimodal/overview');assert r.status_code==200;d=r.json()
    assert d['audio_fully_decoded']==88 and len(d['participants'])==11 and d['transitions']==66
    assert d['results']['checkpoints_trained']==66
    assert not d['producers']['coordination']['trained_model_loaded']
    assert all(r['n_people']==11 and r['n_predictions']==22 for r in d['results']['primary'])


@pytest.mark.parametrize('condition',['H','HS'])
def test_actual_heldout_prediction_and_exact_gate_trace(condition):
    r=client.get('/api/multimodal/learner/P001',params={'cutoff':2,'information':condition});assert r.status_code==200;d=r.json()
    f=d['forecast'];assert f['eligible'] and f['prediction_PD']>=0
    assert 'P001' not in f['train_learners']+f['validation_learners']
    assert len(d['profile']['history'])==2 and d['next_observed_PD'] is None and len(f['trace'])==2
    assert all(len(s['hidden'])==12 for s in f['trace'])


def test_future_result_mutation_does_not_change_real_trained_forecast(monkeypatch):
    d,sha,s=api.sequence_for('P001','3D');a=api.predict_sequence(d,sha,s,2,'H')
    modified=copy.deepcopy(s);modified['rows'][2].update(PD=10000.,coverage_PD=0,dSI=-5000)
    modified['rows'][3]['PD']=99999.
    b=api.predict_sequence(d,sha,modified,2,'H')
    assert a['prediction_PD']==b['prediction_PD'] and a['trace']==b['trace']


@pytest.mark.parametrize('condition',['HC','HSC'])
def test_real_UI_request_cannot_silently_use_synthetic_coordination(condition):
    d=client.get('/api/multimodal/learner/P001',params={'information':condition}).json()
    assert not d['forecast']['eligible'] and d['forecast']['prediction_PD'] is None


def test_explicit_reveal_is_observed_target_not_input():
    a=client.get('/api/multimodal/learner/P001',params={'cutoff':1}).json()
    b=client.get('/api/multimodal/learner/P001/reveal',params={'cutoff':1}).json()
    assert a['next_observed_PD'] is None and b['trial']==2 and b['provenance']=='real_observed_gesture_metric'


@pytest.mark.parametrize('url',['/api/multimodal/learner/P999','/api/multimodal/audio/unknown','/api/multimodal/score/unknown'])
def test_unknown_id_never_becomes_a_filesystem_path(url):
    assert client.get(url).status_code==404


@pytest.mark.parametrize('cutoff',[0,4,-1])
def test_future_history_cutoff_is_bounded(cutoff):
    assert client.get('/api/multimodal/learner/P001',params={'cutoff':cutoff}).status_code==422


def test_experiment_prediction_matches_saved_OOF_result():
    import csv
    _,run=api.paths();rows=list(csv.DictReader((run/'predictions.csv').open()))
    d,_,s=api.sequence_for('P001','3D');sample=f"{s['id']}:T4"
    r=next(x for x in rows if x['sample']==sample and x['model']=='GRU-H-s42')
    f=client.get('/api/multimodal/learner/P001').json()['forecast']
    assert f['prediction_PD']==pytest.approx(float(r['prediction']),abs=1e-7)


def test_summary_dataset_revision_mismatch_abstains():
    d,sha,s=api.sequence_for('P001','3D');f=api.predict_sequence(d,'0'*64,s,3)
    assert not f['eligible'] and f['status']=='dataset_revision_mismatch'


def test_static_laboratory_and_existing_pages_survive():
    for path in ['/web/multimodal.html','/web/labo.html','/web/living.html','/web/seance.html']:
        assert client.get(path).status_code==200
    html=client.get('/web/labo.html').text;assert '/web/multimodal.html' in html
