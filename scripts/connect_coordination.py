"""Single resumable command for genuine producer outputs. Never train the colleague model."""
from pathlib import Path
import argparse,json,os,math
from axis7.multimodal.coordination_adapter import CoordinationPredictor,expected_events,prepare_graph_tensor
from axis7.multimodal.omr_adapter import import_reference,adapt_optical
from axis7.multimodal.fusion import fuse_attempt
from axis7.multimodal.contracts import Unavailable
from axis7.multimodal.experiment import run


def connect(args):
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    steps=[]
    def log(stage,status,detail):
        steps.append({'stage':stage,'status':status,'detail':detail})
        (out/'connection-status.json').write_text(json.dumps({'steps':steps},indent=2,ensure_ascii=False))
    try:
        model=CoordinationPredictor(args.checkpoint,args.config,expected_sha256=args.sha256)
        log('checkpoint','loaded',{'sha256':model.sha256,'strict_state_dict':True,'channels':90})
        if not args.reference_map or not args.alignment_map or not args.control:
            raise Unavailable('confirmed_reference_required','Supply reference-map.json, alignment-map.json and an original control manifest; no timing origins are guessed')
        refs=json.loads(Path(args.reference_map).read_text(encoding='utf-8'))
        maps=json.loads(Path(args.alignment_map).read_text(encoding='utf-8'))
        control=json.loads(Path(args.control).read_text(encoding='utf-8'))
        data_path=Path(args.dataset);data=json.loads(data_path.read_text(encoding='utf-8'));root=data_path.parent
        references={}
        for fragment,r in refs.items():
            if not r.get('tempo_verified') or not r.get('provenance'):
                raise Unavailable('reference_not_accepted','Reference and tempo require explicit supporting provenance')
            if 'optical_analysis' in r:
                analysis=json.loads(Path(r['optical_analysis']).read_text(encoding='utf-8'))
                references[fragment]=adapt_optical(analysis,Path(r['source']).read_bytes(),provenance=r['provenance'],instrument='violin',tempo_verified=True)
            else:
                references[fragment]=import_reference(r['source'],provenance=r['provenance'],instrument='violin',
                                                       tempo_verified=True,kind=r.get('kind','symbolic'))
        def infer(record,ref,learner,attempt,exercise):
            if not record.get('confirmed') or not record.get('evidence'):
                raise Unavailable('ambiguous_correspondence','Alignment needs explicit confirmation and evidence; DTW estimates alone are not accepted')
            if record.get('reference_revision')!=ref.revision:
                raise Unavailable('reference_revision_mismatch','Alignment is for another reference revision')
            observations=[]
            for start in record['window_starts_s']:
                chosen=expected_events(ref,part_id=record['part_id'],alignment_origin_s=record['origin_s'],window_start_s=start)
                tensors=prepare_graph_tensor(record['audio'],[t for _,t in chosen],[e.midi for e,_ in chosen],start_s=start)
                observations.extend(model.predict(tensors,events=[e for e,_ in chosen],reference_revision=ref.revision,
                                                   learner=learner,attempt=attempt,exercise=exercise))
            return fuse_attempt(ref,observations,learner=learner,attempt=attempt,exercise=exercise)
        cr=references[control['fragment']];result=infer(control,cr,'control','original-control',control['fragment'])
        log('original_control','executed',result)
        for s in data['sequences']:
            ref=references.get(s['fragment'])
            if not ref:raise Unavailable('reference_missing',s['fragment'])
            for r in s['rows']:
                if r['key'] not in maps:raise Unavailable('alignment_missing',r['key'])
                result=infer(maps[r['key']],ref,s['learner'],r['key'],s['fragment'])
                if not result['coordination_available']:raise Unavailable('observation_unavailable',r['key'])
                r['coordination']=result['coordination']|{'coverage':result['coverage']}
                r['coordination_available']=True;r['coordination_provenance']='real'
                r['coordination_reference_revision']=ref.revision;r['coordination_checkpoint_sha256']=model.sha256
        target=out/'dataset-with-coordination.json';target.write_text(json.dumps(data,indent=2),encoding='utf-8')
        # Put a dataset pointer beside its media location, preserving all existing datasets.
        export=root/(out.name+'-dataset-with-coordination.json')
        if export.exists():raise ValueError('Dataset revision exists; choose another output name')
        export.write_bytes(target.read_bytes());log('dataset','prepared',str(export))
        summary=run(export,out/'experiment',conditions=('H','HS','HC','HSC'))
        log('experiments','complete',{'checkpoint_count':summary['checkpoints_trained'],'matrix':summary['matrix']})
        active=root/'active.json';temp=active.with_suffix('.next.json')
        temp.write_text(json.dumps({'dataset':export.name,'run':str((out/'experiment').resolve())}));temp.replace(active)
        log('laboratory','ready','The isolated multimodal laboratory reads the new active pointer on its next request. Historical O08 serving is unchanged.')
        return 0
    except (Unavailable,ValueError,FileNotFoundError,RuntimeError) as exc:
        log('blocked',getattr(exc,'code','validation_failed'),str(exc));return 2


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--checkpoint',required=True);p.add_argument('--config',required=True)
    p.add_argument('--sha256');p.add_argument('--reference-map');p.add_argument('--alignment-map');p.add_argument('--control')
    p.add_argument('--dataset',default='runtime/multimodal/dataset.json');p.add_argument('--output',default='artifacts/multimodal/coordination-connected')
    raise SystemExit(connect(p.parse_args()))
