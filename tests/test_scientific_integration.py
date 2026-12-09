"""No training: actual original control + immutable candidate/causality fixtures."""
import json
from pathlib import Path
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from axis7 import scientific_integration as science,selected_dl as selected
from axis7.server import app

def test_original_control_runs_without_touching_learner_profiles():
    if not science.coordination_status().get('executable',False):
        pytest.skip('colleague coordination assets absent (outside git)')
    assert science.coordination_status()['strict_checkpoints']==6
    before=science.sha(science.ROOT/'runtime/learning.sqlite')
    result=science.control_inference()
    assert result['status']=='ok' and len(result['events'])==6
    assert result['max_difference_vs_original_saved_predictions_ms']<1
    assert result['learner_id'] is None and result['attempt_id'] is None and not result['profile_updated']
    assert science.sha(science.ROOT/'runtime/learning.sqlite')==before

def test_asset_mismatch_fails_closed(tmp_path,monkeypatch):
    monkeypatch.setattr(science,'CONTROL',tmp_path)
    assert not science.coordination_status()['executable']
    with pytest.raises(ValueError):science.control_inference()

def test_overview_distinguishes_execution_and_longitudinal_validity():
    response=TestClient(app).get('/api/science/overview');assert response.status_code==200
    d=response.json();assert d['product_reference']['commit']=='913cde8'
    assert not d['coordination']['paired_longitudinal_o08']
    assert not d['omr']['optical_reference_accepted']
    assert not d['master_benchmark']['automatic_promotion']

def test_original_research_reports_are_read_only_and_allowlisted():
    client=TestClient(app)
    response=client.get('/api/science/archives/synthetic-summary')
    assert response.status_code==200 and response.json()['provenance']=='SYNTHETIC'
    assert client.get('/api/science/archives/arbitrary-file.json').status_code==404

def test_unselected_dl_abstains_and_no_pupitre_fields_are_accepted(tmp_path):
    assert selected.predict('singpad','success',{},selected.CONTRACT,registry=tmp_path)['eligibility']['status']=='abstained'
    response=TestClient(app).post('/api/science/selected-dl/forecast',json=dict(source='pupitre',task='success',information_contract=selected.CONTRACT,inputs={}))
    assert response.status_code==422

def test_master_input_is_lossless_and_rejects_future_padding():
    meta={'normalizer':{'xscale':[2,2,2],'contextscale':[2,2],'known_items':[0,1,2],'identity_bits':2}}
    payload=dict(x=[[[2.,0,0]]+[[0.,0,0]]*19],items=[[2]+[0]*19],context=[[2,4]],query=[2],lengths=[1],last=[.5])
    a=selected.arrays(payload,meta);assert a['x'][0,0,0]==1 and a['context'][0,1]==2
    assert a['flat'].shape==(1,125)
    payload['x'][0][1][0]=1
    with pytest.raises(ValueError,match='Padding'):selected.arrays(payload,meta)
    payload['x'][0][1][0]=0;payload['query']=[1.5]
    with pytest.raises(ValueError,match='Integer'):selected.arrays(payload,meta)

def candidate_fixture(tmp_path):
    run=tmp_path/'run';registry=tmp_path/'registry';run.mkdir()
    protocol={'common_info':selected.CONTRACT,'selection':'mean validation primary across three initializations for each neural config; no test access in selection',
              'initialization_seeds':[11,29,47],'implementation':'fixture','environment':{'fixture':True}}
    selected.atomic(run/'protocol.json',protocol)
    selected.atomic(run/'plan.json',{'cases':[dict(dataset='singpad',task='success',fold=i) for i in range(20)]})
    for i in range(20):
        folder=run/'cases/singpad/success'/f'fold-{i:02d}'
        selected.atomic(folder/'complete.json',dict(implementation='fixture',environment=protocol['environment'],case_hash='fixture'))
        for family in ('TabM','EnhancedGRU','RandomForest','HistGradientBoosting','CatBoost','XGBoost','LogisticRegression'):
            p=folder/family;p.mkdir();np.savez(p/'test.npz',fixture=np.zeros(1))
            selected.atomic(p/'result.json',dict(implementation='fixture',environment=protocol['environment'],case_hash='fixture',predictions_sha256=selected.sha(p/'test.npz')))
    folder=run/'cases/singpad/success/fold-00';cfg={'hidden':4};meta=dict(representation=selected.CONTRACT,case_hash='fixture',n_items=3,upper=1.,
        normalizer=dict(xscale=[1,1,1],contextscale=[1,1],known_items=[0,1,2],identity_bits=2))
    selected.atomic(folder/'case.json',meta)
    selected.atomic(folder/'EnhancedGRU/selection.json',dict(case_hash='fixture',selected_config=1,config=cfg,validation_scores=[dict(config=0,score=.4),dict(config=1,score=.3)]))
    p=folder/'EnhancedGRU/config-1/init-11';p.mkdir(parents=True)
    # Random untrained weights are a structural fixture, never a product/research result.
    cp=dict(family='EnhancedGRU',config=cfg,ym=[0.],ys=[1.],signature='fixture',state=selected.Enhanced(3,2,3,4,1).state_dict())
    torch.save(cp,p/'model.pt');np.save(p/'validation.npy',np.zeros(1))
    selected.atomic(p/'complete.json',dict(signature='fixture',checkpoint_sha256=selected.sha(p/'model.pt'),validation_sha256=selected.sha(p/'validation.npy')))
    return run,registry

def test_candidate_connection_requires_complete_evidence_and_keeps_fixed_seed(tmp_path):
    run,registry=candidate_fixture(tmp_path)
    entry=selected.connect(run,'singpad','success','EnhancedGRU','Structural test fixture only',registry)
    assert entry['fold']==0 and entry['initialization_seed']==11 and not entry['real_learner_product_eligible']
    payload=dict(x=[[[0.,0,0]]*20],items=[[0]*20],context=[[0.,0.]],query=[1],lengths=[1],last=[0.])
    value=selected.predict('singpad','success',payload,selected.CONTRACT,registry)
    assert value['eligibility']['status']=='ok' and 0<value['value'][0][0]<1
    (registry/entry['id']/'case.json').write_text('{}')
    with pytest.raises(ValueError,match='integrity'):selected.selected('singpad','success',registry)

def test_incomplete_candidate_cannot_be_promoted(tmp_path):
    run,registry=candidate_fixture(tmp_path)
    (run/'cases/singpad/success/fold-19/complete.json').unlink()
    with pytest.raises(FileNotFoundError):selected.connect(run,'singpad','success','EnhancedGRU','test',registry)
    assert not (registry/'active.json').exists()
