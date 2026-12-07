"""Read-only academic laboratory. No historical serving routes or registries are replaced."""
from pathlib import Path
import hashlib,json,os
from typing import Literal
import torch
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import FileResponse

from ..data import ROOT
from .contracts import Unavailable
from .fusion import longitudinal_profile
from .longitudinal import causal_sample,TrainNormalizer
from .models import MultimodalGRU,batch,eligible_for_checkpoint

router=APIRouter(prefix='/api/multimodal',tags=['Academic multimodal O08'])


def paths():
    root=Path(os.environ.get('DECLIC_MULTIMODAL_DATA',ROOT/'runtime/multimodal'))
    pointer=json.loads((root/'active.json').read_text()) if (root/'active.json').exists() else {}
    run=Path(os.environ.get('DECLIC_MULTIMODAL_RUN',pointer.get('run',ROOT/'artifacts/multimodal/violin-ar-20261207-v1')))
    if not run.resolve().is_relative_to((ROOT/'artifacts/multimodal').resolve()):raise HTTPException(422,'Experimental run outside multimodal artifact root')
    return root,run


def dataset():
    root,_=paths();pointer=json.loads((root/'active.json').read_text()) if (root/'active.json').exists() else {}
    name=os.environ.get('DECLIC_MULTIMODAL_DATASET',pointer.get('dataset','dataset.json'))
    if Path(name).name!=name:raise HTTPException(422,'Dataset filename must be a basename')
    p=root/name
    if not p.exists():raise HTTPException(503,'Prepare Violin AR with scripts/prepare_multimodal.py')
    raw=p.read_bytes();return json.loads(raw),hashlib.sha256(raw).hexdigest()


def sequence_for(learner,condition):
    d,sha=dataset();matches=[s for s in d['sequences'] if s['learner']==learner and s['condition']==condition]
    if len(matches)!=1:raise HTTPException(404,'Unknown or ambiguous participant/condition sequence')
    return d,sha,matches[0]


def predict_sequence(d,sha,s,cutoff,information='H',seed=42):
    root,run=paths()
    has_coordination=all(r.get('coordination_available') and r.get('coordination_provenance')=='real' for r in s['rows'][:cutoff])
    if 'C' in information and not has_coordination:
        return {'eligible':False,'prediction_PD':None,'status':'coordination_unavailable',
                'reason':'Real completed-trial coordination and a confirmed reference alignment are required'}
    p=run/'checkpoints'/f"{s['learner']}-{information}-s{seed}.pt"
    if not p.exists():return {'eligible':False,'prediction_PD':None,'status':'trained_model_unavailable'}
    cp=torch.load(p,map_location='cpu',weights_only=True)
    eligible,reason=eligible_for_checkpoint(cp,learner=s['learner'],target='median_finite_PD',information=information,has_coordination=has_coordination)
    if not eligible or cp['dataset_sha256']!=sha:
        return {'eligible':False,'prediction_PD':None,'status':reason if not eligible else 'dataset_revision_mismatch'}
    sample=causal_sample(s,cutoff,d['references'],information)
    n=TrainNormalizer.from_state(cp['normalizer']);sample=n.transform(sample)
    model=MultimodalGRU(cp['history_dim'],cp['context_dim'],cp['hidden'],use_time=cp['use_time'],task=cp['task'])
    model.load_state_dict(cp['state'],strict=True);model.eval()
    with torch.inference_mode():value,trace=model(*batch([sample]),trace=True)
    steps=[{k:(v[0].tolist() if v.ndim>1 else bool(v[0])) for k,v in step.items()} for step in trace]
    return {'eligible':True,'prediction_PD':float(value[0]),'status':reason,'information':information,'seed':seed,
            'model':f'GRU-{information}-s{seed}','target':'Next-trial median finite PD, not general musical success',
            'heldout_learner':cp['heldout_learner'],'train_learners':cp['train_learners'],
            'validation_learners':cp['validation_learners'],'best_epoch':cp['best_epoch'],
            'checkpoint_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'protocol_sha256':cp['protocol_sha256'],
            'trace':steps,'hidden_dim':model.hidden,'history_shape':list(sample['history'].shape),
            'context':sample['context'].tolist(),'context_dim':model.context_dim,
            'interpretation':'Real experimental out-of-participant inference on a tiny corpus; no prospective pedagogical validation'}


@router.get('/overview')
def overview():
    d,_=dataset();_,run=paths();p=run/'summary.json'
    results=json.loads(p.read_text()) if p.exists() else {'status':'not_complete','primary':[]}
    c_ready=all(r.get('coordination_available') and r.get('coordination_provenance')=='real' for s in d['sequences'] for r in s['rows'])
    return {'dataset':d['dataset'],'participants':sorted({s['learner'] for s in d['sequences']}),
            'attempts':d['attempts'],'sequences':len(d['sequences']),'transitions':d['transitions'],
            'audio_fully_decoded':sum(r['audio']['fully_decoded'] for s in d['sequences'] for r in s['rows']),
            'expert_recordings':len(d['experts']),'invalid_PD_roi':d['invalid_PD_roi'],
            'references':d['references'],'results':results,'limits':d['limitations'],
            'producers':{'omr':{'status':'symbolic_connector_ready','optical_status':'review_required_on_tested_examples',
                                'optical_reference_accepted':False},
                         'coordination':{'status':'genuine_features_available' if c_ready else 'checkpoint_missing','channels':90,'tensor_shape':[1,90,571],
                                         'original_definitions_preserved':True,'trained_model_loaded':False}},
            'states':['producer_available','model_loaded','reference_accepted','symbolic_reference',
                      'checkpoint_missing','observation_unavailable','ambiguous_correspondence',
                      'prediction_ineligible','synthetic','historical','real_experimental']}


@router.get('/learner/{learner}')
def learner_view(learner:str,condition:Literal['2D','3D']='3D',cutoff:int=Query(3,ge=1,le=3),
                 information:Literal['H','HS','HC','HSC']='H'):
    d,sha,s=sequence_for(learner,condition)
    profile=longitudinal_profile(s['rows'],cutoff=cutoff)
    return {'learner':learner,'condition':condition,'fragment':s['fragment'],'cutoff':cutoff,
            'profile':profile,'forecast':predict_sequence(d,sha,s,cutoff,information),
            'reference':d['references'][s['fragment']], 'next_observed_PD':None,
            'calendar_time':{'available':False,'reason':'Only the actual trial order is known'}}


@router.get('/learner/{learner}/reveal')
def reveal(learner:str,condition:Literal['2D','3D']='3D',cutoff:int=Query(3,ge=1,le=3)):
    _,_,s=sequence_for(learner,condition);r=s['rows'][cutoff]
    return {'trial':r['trial'],'observed_PD':r['PD'],'observed_dSI':r['dSI'],
            'coverage_PD':r['coverage_PD'],'provenance':'real_observed_gesture_metric',
            'warning':'Revealed outcome is never used as input of the forecast for this trial'}


@router.get('/audio/{key}')
def audio(key:str):
    d,_=dataset();root,_=paths()
    allowed={r['key']:r['audio']['file'] for s in d['sequences'] for r in s['rows']}
    allowed.update({Path(x['file']).stem:x['file'] for x in d['experts']})
    if key not in allowed:raise HTTPException(404,'Unknown recording identity')
    return FileResponse(root/'audio'/allowed[key],media_type='audio/wav',headers={'Cache-Control':'private, max-age=3600'})


@router.get('/score/{fragment}')
def score(fragment:str):
    d,_=dataset();root,_=paths()
    if fragment not in d['references']:raise HTTPException(404,'Unknown fragment')
    return FileResponse(root/'scores'/d['references'][fragment]['file'],media_type='application/pdf')


@router.get('/hanon')
def hanon():
    from .omr_adapter import import_reference,score_features
    root,_=paths();p=root/'hanon/reference-derived.musicxml'
    try:
        r=import_reference(p,provenance='Published Hanon1 notation rendered/encoded symbolically; not OMR',
                           instrument='piano',tempo_verified=True)
    except (Unavailable,FileNotFoundError) as exc:
        return {'status':'unavailable','reason':str(exc)}
    return {'status':'symbolic_reference','reference':r.model_dump(mode='json'),'features':score_features(r),
            'coordination_status':'checkpoint_missing','alignment_status':'audio_to_note_alignment_not_confirmed',
            'native_optical_success':False}


@router.get('/timing-study')
def timing_study():
    p=ROOT/'artifacts/multimodal/temporal-verification.json'
    return json.loads(p.read_text()) if p.exists() else {'status':'not_run','calendar_intervals_on_Violin_AR':False}
