from pathlib import Path
import copy,json,math,os
import numpy as np
import pytest
import torch
torch.set_num_threads(2)

from axis7.multimodal.contracts import Event,Reference,Tempo,Observation,Unavailable,quarter_to_seconds,seconds_to_quarter
from axis7.multimodal.fusion import fuse_attempt,longitudinal_profile
from axis7.multimodal.longitudinal import causal_sample,TrainNormalizer,ml_vector,temporal_gaps
from axis7.multimodal.models import MultimodalGRU,batch,eligible_for_checkpoint


@pytest.fixture
def ref():
    return Reference(reference_id='ex',revision='r1',source_sha256='a'*64,kind='symbolic',provenance='synthetic test fixture',
        instrument='test',events=tuple(Event(event_id=str(i),part_id='P1',onset_quarter=i,duration_quarter=1,midi=60+i) for i in range(3)),
        tempos=(Tempo(quarter=0,bpm=120,verified=True),))


def observation(ref,event='0',**kw):
    values=dict(observation_id='o'+event,learner='L',attempt='A',exercise='E',reference_revision=ref.revision,
        event_id=event,part_id='P1',offset_ms=10.,status='measured',producer='synthetic-detector',provenance='synthetic')
    values.update(kw);return Observation(**values)


@pytest.mark.parametrize('q,expected',[(0,0),(1,1),(2,2),(3,2.5),(4,3)])
def test_piecewise_quarter_conversion(q,expected):
    tempos=(Tempo(quarter=0,bpm=60,verified=True),Tempo(quarter=2,bpm=120,verified=True))
    assert quarter_to_seconds(q,tempos)==expected
    assert seconds_to_quarter(expected+.7,tempos,offset_s=.7)==pytest.approx(q)


@pytest.mark.parametrize('q',[float('nan'),float('inf'),-1])
def test_invalid_position(q):
    with pytest.raises(ValueError):quarter_to_seconds(q,(Tempo(quarter=0,bpm=120,verified=True),))


def test_default_playback_tempo_is_not_evidence():
    with pytest.raises(Unavailable,match='corroborated'):
        quarter_to_seconds(2,(Tempo(quarter=0,bpm=120,verified=False),))


def test_duplicate_expected_identity(ref):
    with pytest.raises(ValueError):ref.model_copy(update={}).__class__(**{**ref.model_dump(),'events':ref.events+(ref.events[0],)})


def test_missing_is_not_a_failure(ref):
    d=fuse_attempt(ref,[observation(ref)],learner='L',attempt='A',exercise='E')
    assert d['expected_events']==3 and d['missing_events']==2 and d['coverage']==pytest.approx(1/3)
    assert d['success_fraction_bounds']==[pytest.approx(1/3),1.]
    assert d['provenance']==['synthetic']


def test_omission_requires_independent_confirmation(ref):
    with pytest.raises(ValueError):observation(ref,offset_ms=None,status='confirmed_omission')
    o=observation(ref,offset_ms=None,status='confirmed_omission',confirmation='independent teacher annotation')
    d=fuse_attempt(ref,[o],learner='L',attempt='A',exercise='E');assert d['confirmed_omissions']==1 and d['missing_events']==2


def test_duplicate_windows_do_not_double_count(ref):
    a=observation(ref);b=a.model_copy(update={'observation_id':'other-window'})
    d=fuse_attempt(ref,[a,a,b],learner='L',attempt='A',exercise='E');assert d['observed_events']==1


@pytest.mark.parametrize('change',[{'learner':'other'},{'attempt':'other'},{'reference_revision':'other'},{'event_id':'unknown'},{'occurrence':2}])
def test_associations_not_guessed(ref,change):
    with pytest.raises(ValueError):fuse_attempt(ref,[observation(ref,**change)],learner='L',attempt='A',exercise='E')


def test_conflicting_revisions_require_resolution(ref):
    with pytest.raises(ValueError):fuse_attempt(ref,[observation(ref),observation(ref,observation_id='different',offset_ms=500)],learner='L',attempt='A',exercise='E')


@pytest.fixture
def sequence():
    return {'id':'person_2D_F1','learner':'person','condition':'2D','fragment':'F1','rows':[
        {'PD':.2+i*.02,'dSI':.1,'coverage_PD':.9,'trial':i+1,'timestamp':None} for i in range(4)]}


def test_future_outcomes_coverage_and_audio_cannot_change_forecast_inputs(sequence):
    refs={'F1':{'features':[3,8,-2,1,2]}}
    a=causal_sample(sequence,2,refs,'HS');other=copy.deepcopy(sequence)
    other['rows'][2].update(PD=999,dSI=-999,coverage_PD=0,audio='another recording',timestamp='2100-01-01T00:00:00Z')
    other['rows'][3]['PD']=-500
    b=causal_sample(other,2,refs,'HS')
    np.testing.assert_array_equal(ml_vector(a),ml_vector(b));np.testing.assert_array_equal(a['gaps'],b['gaps'])
    assert 'target' not in a


def test_actual_past_changes_representation(sequence):
    a=causal_sample(sequence,2,{},'H');sequence['rows'][0]['PD']=.8
    b=causal_sample(sequence,2,{},'H');assert not np.array_equal(ml_vector(a),ml_vector(b))


def test_current_feature_labels_are_not_scalar_successes(sequence):
    s=causal_sample(sequence,1,{},with_label=True)
    assert s['history'][0,0]==pytest.approx(.2) and s['target']==pytest.approx(.22)


@pytest.mark.parametrize('information',['HC','HSC'])
def test_coordination_conditions_cannot_be_run_with_missing_or_synthetic_measurements(sequence,information):
    refs={'F1':{'features':[3,8,-2,1,2]}}
    with pytest.raises(Unavailable):causal_sample(sequence,2,refs,information)
    for r in sequence['rows']:
        r.update(coordination_available=True,coordination_provenance='synthetic',coordination={'signed_median_ms':0})
    with pytest.raises(Unavailable):causal_sample(sequence,2,refs,information)


def test_normalizer_records_only_training_people(sequence):
    s=causal_sample(sequence,2,{});n=TrainNormalizer().fit([s]);before=n.state()
    other=copy.deepcopy(s);other['learner']='heldout';other['history']*=10000;n.transform(other)
    assert n.state()==before and n.training_learners==['person']


def test_order_is_not_calendar_time(sequence):
    assert np.all(temporal_gaps(sequence['rows'])==0)
    rows=[{'timestamp':'2026-01-01T00:00:00Z'},{'timestamp':'2026-01-04T00:00:00Z'}]
    assert temporal_gaps(rows)[1,0]==pytest.approx(math.log1p(3))
    with pytest.raises(ValueError):temporal_gaps(rows[::-1])


def test_padding_cannot_change_hidden_or_prediction(sequence):
    sample=causal_sample(sequence,1,{});torch.manual_seed(42)
    m=MultimodalGRU(5,6).eval();x,mask,c,i,g=batch([sample])
    with torch.inference_mode():
        a=m(x,mask,c,i,g);bad=torch.cat([x,torch.full((1,3,5),10000.)],1)
        b=m(bad,torch.tensor([[True,False,False,False]]),c,i,torch.zeros(1,4,2))
    torch.testing.assert_close(a,b)


def test_trace_is_exact_pytorch_grucell_and_actual_prediction(sequence):
    sample=causal_sample(sequence,3,{});m=MultimodalGRU(5,6).eval();x,mask,c,i,g=batch([sample])
    with torch.inference_mode():
        pred,trace=m(x,mask,c,i,g,trace=True);h=torch.zeros(1,m.hidden)
        for t,step in enumerate(trace):
            h=m.cell(x[:,t],h);torch.testing.assert_close(step['hidden'],h)
        expected=torch.nn.functional.softplus(m.head(torch.cat([h,c,m.item(i)],1)).squeeze(1))
        torch.testing.assert_close(pred,expected)
        assert all(torch.all((v[k]>=0)&(v[k]<=1)) for v in trace for k in ('reset','update'))


def test_missing_calendar_mask_prevents_fabricated_decay(sequence):
    s=causal_sample(sequence,2,{});m=MultimodalGRU(5,6,use_time=True).eval();x,mask,c,i,g=batch([s])
    with torch.inference_mode():
        a=m(x,mask,c,i,g);g[:,:,0]=10000;b=m(x,mask,c,i,g)
    torch.testing.assert_close(a,b)


def test_classification_head_is_only_prepared_on_synthetic_fixture(sequence):
    s=causal_sample(sequence,2,{});m=MultimodalGRU(5,6,task='independent_timing_classification')
    loss=torch.nn.functional.binary_cross_entropy_with_logits(m(*batch([s])),torch.tensor([1.]))
    loss.backward();assert torch.isfinite(loss)
    ok,_=eligible_for_checkpoint({'target':'independent_timing_classification','information':'H','heldout_learner':'person'},learner='person',target='independent_timing_classification',information='H',has_coordination=False)
    assert not ok


def test_wrong_domain_or_training_learner_cannot_serve_PD_model():
    c={'target':'median_finite_PD','information':'H','heldout_learner':'P001','train_learners':['P002'],'validation_learners':['P003']}
    assert eligible_for_checkpoint(c,learner='P001',target='median_finite_PD',information='H',has_coordination=False)[0]
    assert not eligible_for_checkpoint(c,learner='P002',target='median_finite_PD',information='H',has_coordination=False)[0]
    assert not eligible_for_checkpoint(c,learner='P001',target='singing_success',information='H',has_coordination=False)[0]


def test_missing_checkpoint_never_constructs_fake_network(tmp_path,monkeypatch):
    from axis7.multimodal import coordination_adapter as c
    monkeypatch.setattr(c,'native',lambda:pytest.fail('Random native model construction must not occur'))
    with pytest.raises(Unavailable,match='Original coordination'):c.CoordinationPredictor(tmp_path/'missing.pt',{})


def native_root():
    root=Path(__file__).resolve().parents[3]/'integration-feasibility/omr-original'
    if not (root/'src/omr/music/score.py').exists():pytest.skip('External original OMR project not supplied')
    return root


def test_native_score_chords_rests_and_real_musicxml(tmp_path,monkeypatch):
    monkeypatch.setenv('DECLIC_OMR_ROOT',str(native_root()))
    from axis7.multimodal.omr_adapter import native_modules,import_reference,score_features
    _,xml,midi=native_modules()
    b=b'''<score-partwise version="4.0"><part-list><score-part id="P1"><part-name>Test</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes><direction><sound tempo="120"/></direction><note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration></note><note><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>1</duration></note><note><rest/><duration>3</duration></note></measure></part></score-partwise>'''
    p=tmp_path/'test.musicxml';p.write_bytes(b)
    r=import_reference(p,provenance='synthetic format fixture',tempo_verified=True)
    assert len(r.events)==3 and sum(e.rest for e in r.events)==1
    assert sorted(e.midi for e in r.events if not e.rest)==[60,64]
    assert score_features(r)['simultaneous_note_excess']==1
    m=tmp_path/'test.mid';m.write_bytes(midi.write_midi(xml.read_musicxml(b)))
    r2=import_reference(m,provenance='synthetic roundtrip',tempo_verified=True)
    assert sorted(e.midi for e in r2.events if not e.rest)==[60,64]


def test_optical_rejection_is_not_converted_into_reference():
    from axis7.multimodal.omr_adapter import adapt_optical
    with pytest.raises(Unavailable):adapt_optical({'status':'review_required','score':{'events':[]}},b'fake',provenance='synthetic')


def test_real_dataset_all_audio_and_finite_labels():
    p=Path(__file__).resolve().parents[1]/'runtime/multimodal/dataset.json'
    if not p.exists():pytest.skip('Dataset preparation has not run')
    d=json.loads(p.read_text(encoding='utf-8'));rs=[r for s in d['sequences'] for r in s['rows']]
    assert len(rs)==88 and len(d['sequences'])==22 and d['transitions']==66
    assert d['invalid_PD_roi']==62 and all(r['audio']['fully_decoded'] for r in rs)
    assert all(math.isfinite(r['PD']) and math.isfinite(r['dSI']) for r in rs)
    assert all(r['timestamp'] is None and r['coordination'] is None for r in rs)


def test_native_90_channel_order_and_padding_on_explicitly_synthetic_audio(tmp_path):
    import soundfile as sf
    from axis7.multimodal.coordination_adapter import prepare_graph_tensor,CHANNELS
    y=np.sin(np.arange(64000)*2*np.pi*440/16000).astype(np.float32)*.1
    p=tmp_path/'SYNTHETIC-not-a-learner.wav';sf.write(p,y,16000,subtype='FLOAT')
    b=prepare_graph_tensor(p,[500.,1500.,3500.],[69,69,69])
    assert b['x'].shape==(1,90,571) and len(CHANNELS)==90
    assert CHANNELS[64]=='positive_flux' and CHANNELS[65]=='chroma_0' and CHANNELS[77]=='expected_pitch_class_0'
    x=b['x'].numpy()[0];assert not np.any(x[:,:85]) and not np.any(x[:,-85:])
    assert x[89,85+50]==1 and x[89,85+150]==1 and x[77+9,85+50]==1
    assert torch.isfinite(b['x']).all() and b['nmask'].all()
