"""Read-only integration into the existing product and scientific laboratories.

Coordination observations belong to URMP controls, never to unrelated learners.
Optical review states, historical results and future-model eligibility stay distinct.
"""
import hashlib,json,threading
from pathlib import Path
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field
from .data import ROOT
from . import selected_dl

router=APIRouter(prefix='/api/science',tags=['Scientific integration'])
CONTROL=ROOT/'runtime/coordination';EVIDENCE=ROOT/'artifacts/multimodal/coordination-control-evidence.json'
_lock=threading.Lock()
ARCHIVE_REPORTS={
 'synthetic-summary':('synthetic','v1/report/summary.json','Synthétique : synthèse et limites'),
 'multitask-pilot':('multitask','v1/pilot-decision.json','Multitâche : décision du pilote'),
 'skills-independent-F':('multitask','closure-v1/independent-F.json','Compétences : confirmation indépendante F'),
 'tabm-singpad-42':('tabm','v1/singpad/seed-42/result.json','TabM : SingPAD, split42 historique')}
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def coordination_status():
    try:
        manifest=read(CONTROL/'manifest.json')
        if not all((CONTROL/e['path']).is_file() and sha(CONTROL/e['path'])==e['sha256'] for e in manifest['files']):raise ValueError('Asset integrity check failed')
        ev=read(EVIDENCE)
        if sha(EVIDENCE)!=manifest['evidence_sha256']:raise ValueError('Evidence changed')
        strict=[r for r in ev['compatibility'] if r.get('strict_load')]
        return {'status':'control_verified','executable':len(strict)==6,'strict_checkpoints':len(strict),'total_checkpoints':len(ev['checkpoint_inventory']),
          'control':'03_Dance_fl_cl / M1 / 8-12 seconds / six notes','source':'real URMP audio; symbolic reference from original colleague alignment',
          'observation_unit':'offset_ms, negative early and positive late','paired_longitudinal_o08':False,
          'violin_ar_coordination_available':False,'pupitre_profile_association':False,
          'reason':'No verified link from these URMP excerpts to a learner with repeated attempts and future outcomes',
          'saved_control_max_difference_ms':next(r['max_difference_vs_saved_ms'] for r in ev['inferences'] if r['example']=='original_saved_validation_clip'),
          'inference_endpoint':'/api/science/coordination/control','scientific_superiority':'not established by execution'}
    except (OSError,ValueError,KeyError,TypeError,StopIteration) as exc:
        return {'status':'unavailable','executable':False,'reason':str(exc),'paired_longitudinal_o08':False}

def control_inference():
    status=coordination_status()
    if not status['executable']:raise ValueError('Coordination assets unavailable or modified')
    from .multimodal.coordination_adapter import CoordinationPredictor,prepare_graph_tensor
    ev=read(EVIDENCE);example=next(v for v in ev['inferences'] if v['example']=='genuine_unwarped_URMP')
    checkpoint=next(e for e in ev['checkpoint_inventory'] if '/Graphe-partition_' in e['path'])
    import librosa,torch,numpy as np
    model=CoordinationPredictor(CONTROL/'model'/Path(checkpoint['path']).name,CONTROL/'model/config.json',expected_sha256=checkpoint['sha256'])
    # The known control uses exact source note identities; no new association inferred.
    identity=read(CONTROL/'manifest.json')
    if identity['note_ids']!=example['notes']:raise ValueError('Control note correspondence changed')
    pitches=identity['midi']
    batch=prepare_graph_tensor(CONTROL/'control.wav',example['expected_ms'],pitches)
    with torch.inference_mode():on,offset,_=model.model(batch['x'],batch['e_ms'],batch['midi'],batch['nmask'])
    values=offset[0].cpu().numpy()*100
    difference=float(np.max(np.abs(values-np.asarray(example['saved_predicted_ms']))))
    if not np.isfinite(values).all() or difference>1.:raise ValueError('Original control predictions not reproduced within 1 ms')
    return {'status':'ok','kind':'observation','quantity':'timing_offset_ms','provenance':'real','model_sha256':model.sha256,
      'exercise':'URMP 03_Dance_fl_cl','performer_within_recording':'M1','recording_window_seconds':[8,12],
      'learner_id':None,'attempt_id':None,'reference_kind':'symbolic_aligned_reference_not_optical_OMR',
      'events':[{'event_id':n,'expected_ms':t,'offset_ms':float(v)} for n,t,v in zip(example['notes'],example['expected_ms'],values)],
      'summary':{'median_offset_ms':float(np.median(values)),'mean_absolute_offset_ms':float(np.mean(abs(values))),
                 'fraction_within_80ms':float(np.mean(abs(values)<=80))},
      'max_difference_vs_original_saved_predictions_ms':difference,'control_tolerance_ms':1.,
      'scientific_scope':'Functional inference control; no new benchmark, future-performance or latent-skill validation',
      'profile_updated':False,'audio':'/api/science/coordination/audio'}

@router.get('/overview')
def overview():
    selected=[]
    for source,task in [('singpad','success'),('yousician','performance'),('amme','performance'),('violin','PD')]:
        try:
            entry=selected_dl.selected(source,task)
            if entry:selected.append(entry[1])
        except (OSError,ValueError,KeyError):pass
    history=ROOT/'artifacts/science-history';inventory=[]
    for name in ('synthetic','multitask','tabm'):
        folder=history/name;inventory.append({'domain':name,'saved_result_files':sum(1 for p in folder.rglob('*.json')) if folder.exists() else 0,
           'reports':[{'label':label,'url':'/api/science/archives/'+key,'sha256':sha(folder/path)} for key,(domain,path,label) in ARCHIVE_REPORTS.items() if domain==name and (folder/path).is_file()],
           'interpretation':'Archived research; distinct datasets, tasks, representations and protocols, no pooled ranking'})
    omr=read(ROOT/'artifacts/multimodal/omr-verified-capabilities.json') if (ROOT/'artifacts/multimodal/omr-verified-capabilities.json').exists() else {'status':'unavailable'}
    return {'product_reference':{'branch':'design/product-perfection','commit':'913cde8','learner_pages_preserved':True},
       'coordination':coordination_status(),'omr':omr,'research_archives':inventory,
       'master_benchmark':{'status':'awaiting_reviewed_results','selected_dl':selected,'automatic_promotion':False,
           'selection':'Validation-only configurations; fixed fold0 and first initialization for representative inference; explicit architecture decision',
           'source_groups_must_be_complete':True,'does_not_wait_for_other_sources':True,
           'pupitre_exercise_eligibility':'abstained: no validated mapping to the 12 product exercise types'},
       'limits':['Technical execution is not evidence of scientific superiority.',
                 'URMP musician labels and simulated profiles are not a longitudinal learner cohort.',
                 'No historical scientific result, producer or scoring protocol is replaced.']}

@router.get('/archives/{report_id}')
def archive_report(report_id:str):
    if report_id not in ARCHIVE_REPORTS:raise HTTPException(404,'Unknown preserved report')
    domain,path,_=ARCHIVE_REPORTS[report_id];p=ROOT/'artifacts/science-history'/domain/path
    if not p.is_file():raise HTTPException(404,'Report unavailable')
    return FileResponse(p,media_type='application/json',headers={'X-Declic-Provenance':'historical research; preserve original scope'})

@router.post('/coordination/control')
def infer_control():
    if not _lock.acquire(blocking=False):raise HTTPException(409,'An inference control is already running')
    try:return control_inference()
    except (ValueError,OSError,RuntimeError,KeyError) as exc:raise HTTPException(503,str(exc)) from exc
    finally:_lock.release()

@router.get('/coordination/audio')
def audio():
    if not coordination_status()['executable']:raise HTTPException(503,'Verified control unavailable')
    return FileResponse(CONTROL/'control.wav',media_type='audio/wav')

class CandidateInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    source:str=Field(pattern='^(singpad|yousician|amme|violin)$')
    task:str=Field(pattern='^(success|performance|PD)$')
    information_contract:str
    inputs:dict

@router.post('/selected-dl/forecast')
def selected_forecast(body:CandidateInput):
    try:return selected_dl.predict(body.source,body.task,body.inputs,body.information_contract)
    except (ValueError,KeyError,TypeError,RuntimeError,OSError) as exc:raise HTTPException(422,str(exc)) from exc
