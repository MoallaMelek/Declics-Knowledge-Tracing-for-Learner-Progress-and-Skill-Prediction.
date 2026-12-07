"""Prepare all real Violin AR attempts and decode all 88 recordings, with no fabricated events."""
from pathlib import Path
import argparse, csv, hashlib, io, json, re, shutil, zipfile
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from math import gcd

CHECKS={'Audio_Data.zip':'cb7bbf980968146805cad37d1772b0e9',
        'Avatar_Data.zip':'c25e1ff1a1a002a2c5f96a530f1eca4e',
        'Scores.zip':'e42131285bac00bb5ee3ac543df3f712',
        'Analyzed_Data.zip':'7c9db9751d7997dcd57f42795a85e9b3'}
METADATA={'F1':('First_Violin_F1.pdf',3,8,-2,1),
          'F2':('First_Violin_F2.pdf',5,4,0,1),
          'F3':('Second_Violin_F3.pdf',4,4,1,2),
          'F4':('Second_Violin_F4.pdf',2,4,1,2)}


def hashfile(p,kind='sha256'):
    h=hashlib.new(kind)
    with Path(p).open('rb') as f:
        while b:=f.read(4*1024*1024):h.update(b)
    return h.hexdigest()


def prepare(archives,output):
    archives,output=Path(archives),Path(output);output.mkdir(parents=True,exist_ok=True)
    sources=[]
    for name,md5 in CHECKS.items():
        p=archives/name;actual=hashfile(p,'md5')
        if actual!=md5:raise ValueError(f'Original archive hash mismatch: {name}')
        sources.append({'file':name,'md5':actual,'sha256':hashfile(p),'bytes':p.stat().st_size})
    references={}
    with zipfile.ZipFile(archives/'Scores.zip') as z:
        for fragment,(name,num,den,key,rank) in METADATA.items():
            member=next(n for n in z.namelist() if Path(n).name==name and not n.startswith('__MACOSX'))
            b=z.read(member);p=output/'scores'/name;p.parent.mkdir(exist_ok=True);p.write_bytes(b)
            references[fragment]={'file':name,'sha256':hashlib.sha256(b).hexdigest(),
                'initial_meter':[num,den],'initial_key_fifths':key,'part_rank':rank,'pages':2,
                'features':[float(num),float(den),float(key),float(rank),2.],
                'feature_names':['initial_meter_numerator','initial_meter_denominator','initial_key_fifths','violin_part_rank','PDF_pages'],
                'provenance':'Agent-read initial PDF notation and published part/file identity; not optical recognition',
                'feature_scope':'Initial notational context only; not complete note-level difficulty',
                'full_symbolic_reference_available':False,'tempo_verified':False,
                'warning':'Written meter changes, repeats, tremolo, chords and multi-measure rests are not transcribed here'}
    attempts=[]
    with zipfile.ZipFile(archives/'Analyzed_Data.zip') as z:
        for n in sorted(z.namelist()):
            if not n.endswith('.csv') or n.startswith('__MACOSX'):continue
            key=Path(n).stem.removesuffix('_AnalyzedData')
            m=re.fullmatch(r'(P\d+)_T([1-4])_(2D|3D)_(F[1-4])',key)
            if not m:raise ValueError(n)
            raw=z.read(n);data=list(csv.DictReader(io.StringIO(raw.decode())))
            pd=np.array([float(r['PD']) for r in data]);ds=np.array([float(r['dSI']) for r in data])
            vp,vs=np.isfinite(pd),np.isfinite(ds)
            if not vp.any() or not vs.any():raise ValueError('No observed target: '+key)
            attempts.append({'key':key,'learner':m[1],'trial':int(m[2]),'condition':m[3],'fragment':m[4],
                'PD':float(np.median(pd[vp])),'dSI':float(np.median(ds[vs])),
                'n_roi':len(data),'valid_PD':int(vp.sum()),'valid_dSI':int(vs.sum()),
                'coverage_PD':float(vp.mean()),'coverage_dSI':float(vs.mean()),
                'timestamp':None,'elapsed_days':None,'annotation_sha256':hashlib.sha256(raw).hexdigest(),
                'provenance':'real_observed_gesture_metric','coordination':None,'coordination_available':False})
    lookup={r['key']:r for r in attempts};seen=set()
    audio=output/'audio';audio.mkdir(exist_ok=True)
    with zipfile.ZipFile(archives/'Audio_Data.zip') as z:
        members=[n for n in z.namelist() if n.endswith('.wav') and not n.startswith('__MACOSX')]
        for i,n in enumerate(members):
            key=Path(n).stem.removesuffix('_Audio')
            if key not in lookup or key in seen:raise ValueError('Ambiguous audio/result join: '+key)
            seen.add(key);raw=z.read(n);x,sr=sf.read(io.BytesIO(raw),dtype='float32',always_2d=True)
            info=sf.info(io.BytesIO(raw))
            if not len(x) or not np.isfinite(x).all():raise ValueError('Invalid audio '+key)
            p=audio/(key+'.wav');y=x.mean(axis=1);g=gcd(sr,16000)
            if sr!=16000:y=resample_poly(y,16000//g,sr//g)
            sf.write(p,y,16000,subtype='PCM_16')
            lookup[key]['audio']={'file':p.name,'source_member':n,'source_sha256':hashlib.sha256(raw).hexdigest(),
                'original_sr':sr,'original_channels':x.shape[1],'original_subtype':info.subtype,
                'frames':len(x),'seconds':len(x)/sr,'fully_decoded':True,
                'derived_sr':16000,'derived_channels':1,'derived_sha256':hashfile(p)}
            print(f'audio {i+1}/88 {key}',flush=True)
    if seen!=set(lookup) or len(seen)!=88:raise ValueError('Incomplete audio correspondence')
    experts=[]
    with zipfile.ZipFile(archives/'Avatar_Data.zip') as z:
        for n in z.namelist():
            if not n.endswith('.wav') or n.startswith('__MACOSX'):continue
            raw=z.read(n);x,sr=sf.read(io.BytesIO(raw),dtype='float32',always_2d=True)
            if not np.isfinite(x).all():raise ValueError('Invalid expert audio')
            y=x.mean(axis=1);g=gcd(sr,16000)
            if sr!=16000:y=resample_poly(y,16000//g,sr//g)
            name=Path(n).name;sf.write(audio/name,y,16000,subtype='PCM_16')
            experts.append({'file':name,'sha256':hashfile(audio/name),'source_sha256':hashlib.sha256(raw).hexdigest(),
                            'seconds':len(x)/sr,'role':'expert_reference_not_learner'})
    sequences=[]
    for learner,condition,fragment in sorted({(r['learner'],r['condition'],r['fragment']) for r in attempts}):
        rows=sorted([r for r in attempts if (r['learner'],r['condition'],r['fragment'])==(learner,condition,fragment)],key=lambda r:r['trial'])
        assert [r['trial'] for r in rows]==[1,2,3,4]
        sequences.append({'id':f'{learner}_{condition}_{fragment}','learner':learner,'condition':condition,'fragment':fragment,'rows':rows})
    result={'schema_version':1,'dataset':'Violin AR','source':'https://zenodo.org/records/8147435','license':'CC BY 4.0',
        'target':'median finite observed PD in next trial','participants':11,'attempts':88,'sequences':sequences,
        'transitions':sum(len(s['rows'])-1 for s in sequences),'sources':sources,'references':references,'experts':experts,
        'roi_rows':sum(r['n_roi'] for r in attempts),'invalid_PD_roi':sum(r['n_roi']-r['valid_PD'] for r in attempts),
        'invalid_dSI_roi':sum(r['n_roi']-r['valid_dSI'] for r in attempts),'all_audio_decoded':True,
        'limitations':['11 independent people, not 7512','Calendar dates absent','No note-level audio alignment verified',
                       'HS uses initial published notation metadata, not an accepted complete OMR transcription',
                       'PD is gesture distance, not general mastery','Coordination unavailable until original checkpoint and confirmed reference alignment']}
    target=output/'dataset.json';target.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    (output/'dataset.sha256').write_text(hashfile(target))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archives',required=True);p.add_argument('--output',default='runtime/multimodal')
    a=p.parse_args();d=prepare(a.archives,a.output);print(json.dumps({k:v for k,v in d.items() if k not in ('sequences','references','sources')},indent=2))
