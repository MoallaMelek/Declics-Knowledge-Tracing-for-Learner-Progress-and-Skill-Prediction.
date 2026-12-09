"""Read-only academic laboratory. No historical serving routes or registries are replaced."""
from pathlib import Path
import hashlib,json,os
from typing import Literal
import torch
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import FileResponse

from .analysis import seed_variability,temporal_consistency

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
    return {'dataset':d['dataset'],'participants':sorted({s['learner'] for s in d['sequences']}),
            'attempts':d['attempts'],'sequences':len(d['sequences']),'transitions':d['transitions'],
            'audio_fully_decoded':sum(r['audio']['fully_decoded'] for s in d['sequences'] for r in s['rows']),
            'expert_recordings':len(d['experts']),'invalid_PD_roi':d['invalid_PD_roi'],
            'references':d['references'],'results':results,'limits':d['limitations'],
            'producers':producer_states(d),'active':active_state(),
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


def _hanon_coordination():
    # Hanon is a piano reference: the coordination network (strings, woodwinds, brass) never applies to it, even when
    # its verified weights are installed. Say which of the two reasons holds instead of a stale "missing".
    from ..scientific_integration import coordination_status
    return 'outside_domain_piano' if coordination_status().get('executable') else 'checkpoint_missing'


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
            'coordination_status':_hanon_coordination(),'alignment_status':'audio_to_note_alignment_not_confirmed',
            'native_optical_success':False}


@router.get('/timing-study')
def timing_study():
    p=ROOT/'artifacts/multimodal/temporal-verification.json'
    return json.loads(p.read_text()) if p.exists() else {'status':'not_run','calendar_intervals_on_Violin_AR':False}


# ---------------------------------------------------------------------------------------------
# Finalisation (Claude, 2026-12-07): dynamic producer states, score previews, post-hoc analyses.
# These routes only read existing files; none trains a model or writes a result.
# ---------------------------------------------------------------------------------------------

def _pointer():
    root,_=paths();p=root/'active.json'
    return json.loads(p.read_text()) if p.exists() else {}


def active_state():
    root,run=paths();pointer=_pointer();d,sha=dataset()
    return {'pointer_file':'active.json' if pointer else None,
            'dataset':os.environ.get('DECLIC_MULTIMODAL_DATASET',pointer.get('dataset','dataset.json')),'dataset_sha256':sha,
            'run':run.name,'run_relative':str(run.resolve().relative_to(ROOT.resolve())).replace('\\','/') if run.resolve().is_relative_to(ROOT.resolve()) else run.name,
            'run_status':json.loads((run/'summary.json').read_text()).get('status') if (run/'summary.json').exists() else 'missing',
            'source':'environment' if os.environ.get('DECLIC_MULTIMODAL_RUN') else ('active_pointer' if pointer else 'default_v1')}


def last_connection_attempt():
    """Most recent connection-status.json written by scripts/connect_coordination.py, if any."""
    found=sorted((ROOT/'artifacts/multimodal').glob('*/connection-status.json'),key=lambda p:p.stat().st_mtime)
    if not found:return {'attempted':False}
    steps=json.loads(found[-1].read_text(encoding='utf-8')).get('steps',[])
    last=steps[-1] if steps else {}
    return {'attempted':True,'folder':found[-1].parent.name,'last_stage':last.get('stage'),'last_status':last.get('status'),
            'detail':last.get('detail') if isinstance(last.get('detail'),str) else None,'stages':[s.get('stage') for s in steps]}


def producer_states(d):
    from ..scientific_integration import coordination_status
    rows=[r for s in d['sequences'] for r in s['rows']]
    real=[r for r in rows if r.get('coordination_available') and r.get('coordination_provenance')=='real']
    hashes=sorted({r.get('coordination_checkpoint_sha256') for r in real if r.get('coordination_checkpoint_sha256')})
    complete=len(real)==len(rows) and bool(rows)
    kinds=sorted({ref.get('kind','pdf_metadata') for ref in d['references'].values()})
    optical=any(ref.get('kind')=='optical' and ref.get('accepted') for ref in d['references'].values())
    full=sum(bool(ref.get('full_symbolic_reference_available')) for ref in d['references'].values())
    return {'omr':{'status':'optical_reference_accepted' if optical else 'symbolic_connector_ready',
                   'optical_status':'accepted' if optical else 'review_required_on_tested_examples',
                   'optical_reference_accepted':optical,'reference_kinds':kinds,
                   'full_symbolic_references':full,'references':len(d['references'])},
            'coordination':{'status':'genuine_features_available' if complete else ('partial_real_features' if real else 'checkpoint_missing'),
                            'scope':'active Violin AR dataset; cohort-bound model/observations',
                            'external_urmp_control':coordination_status(),
                            'channels':90,'tensor_shape':[1,90,571],'original_definitions_preserved':True,
                            'trained_model_loaded':bool(hashes),'checkpoint_sha256':hashes,
                            'rows_with_real_coordination':len(real),'rows':len(rows),
                            'last_connection_attempt':last_connection_attempt()}}


@router.get('/producers')
def producers():
    d,_=dataset();return {'producers':producer_states(d),'active':active_state()}


@router.get('/score-preview/{fragment}')
def score_preview(fragment:str):
    """PNG of page 1 rendered from the original PDF (scripts/render_score_previews.py). Not OMR."""
    d,_=dataset();root,_=paths()
    if fragment not in d['references']:raise HTTPException(404,'Unknown fragment')
    manifest=root/'score-previews/manifest.json'
    if not manifest.exists():raise HTTPException(503,'Render previews with scripts/render_score_previews.py')
    entry=json.loads(manifest.read_text(encoding='utf-8'))['previews'].get(fragment)
    if not entry or entry['source_sha256']!=d['references'][fragment]['sha256'] or Path(entry['file']).name!=entry['file']:
        raise HTTPException(409,'Preview does not match the prepared PDF revision; render it again')
    png=root/'score-previews'/entry['file']
    if hashlib.sha256(png.read_bytes()).hexdigest()!=entry['png_sha256']:raise HTTPException(409,'Preview file changed after rendering')
    return FileResponse(png,media_type='image/png',headers={'Cache-Control':'private, max-age=3600',
                        'X-Declic-Role':'display preview of the published PDF; not OMR','X-Declic-Pages':str(entry['page_count'])})


@router.get('/score-preview-info/{fragment}')
def score_preview_info(fragment:str):
    d,_=dataset();root,_=paths()
    if fragment not in d['references']:raise HTTPException(404,'Unknown fragment')
    manifest=root/'score-previews/manifest.json'
    if not manifest.exists():return {'available':False}
    m=json.loads(manifest.read_text(encoding='utf-8'));entry=m['previews'].get(fragment)
    return {'available':bool(entry),'page':1,'page_count':entry['page_count'] if entry else None,
            'renderer':m.get('renderer'),'role':m.get('role'),'source_sha256':entry['source_sha256'] if entry else None}


@router.get('/analysis')
def analysis():
    _,run=paths()
    if not (run/'predictions.csv').exists() or not (run/'summary.json').exists():return {'status':'not_complete'}
    return seed_variability(run)


@router.get('/timing-consistency')
def timing_consistency():
    if not (ROOT/'artifacts/multimodal/temporal-verification.json').exists():return {'status':'not_run'}
    return temporal_consistency(ROOT)


@router.get('/alignment')
def alignment():
    root,_=paths();p=root/'audio-alignment-estimates.json'
    if not p.exists():return {'status':'not_run'}
    a=json.loads(p.read_text(encoding='utf-8'));records=a.get('records',[])
    costs=[r['mean_chroma_cost'] for r in records if isinstance(r.get('mean_chroma_cost'),(int,float))]
    return {'status':'diagnostic_estimate_not_validated','method':a.get('method'),'n_recordings':a.get('n_recordings'),
            'confirmed_score_to_audio_alignment':bool(a.get('confirmed_score_to_audio_alignment')),
            'note_level_verified':sum(bool(r.get('note_level_verified')) for r in records),
            'statuses':sorted({r.get('status') for r in records}),
            'mean_chroma_cost':{'min':min(costs),'median':sorted(costs)[len(costs)//2],'max':max(costs)} if costs else None,
            'records':[{k:r.get(k) for k in ('key','status','note_level_verified','learner_seconds','expert_seconds','mean_chroma_cost')}
                       |{'anchors':len(r.get('anchors_seconds') or [])} for r in records],
            'limits':a.get('limits',[])}


@router.get('/alignment/{key}')
def alignment_record(key:str):
    root,_=paths();p=root/'audio-alignment-estimates.json'
    if not p.exists():raise HTTPException(404,'Alignment diagnostic not run')
    for r in json.loads(p.read_text(encoding='utf-8')).get('records',[]):
        if r.get('key')==key:return r|{'warning':'Coarse audio-to-expert estimate; not a note-level alignment, not coordination output'}
    raise HTTPException(404,'Unknown recording identity')
