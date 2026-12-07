"""Coarse audio-to-expert diagnostic, never note labels or a replacement coordination model."""
from pathlib import Path
import argparse,json,hashlib
import numpy as np
import torch
import soundfile as sf
from scipy.spatial.distance import cdist


def chroma(path,filterbank):
    x,sr=sf.read(path,dtype='float32');assert sr==16000 and x.ndim==1
    with torch.inference_mode():
        s=torch.stft(torch.from_numpy(x),2048,4096,2048,torch.hann_window(2048),center=True,pad_mode='constant',return_complex=True).abs()**2
        c=(filterbank@s).numpy().T
    # Coarse half-second cells; these are not musical-note events.
    n=min(500,max(2,int(len(x)/sr/.5)));groups=np.array_split(c,n)
    v=np.stack([g.mean(0) if len(g) else np.zeros(12) for g in groups])
    v=v/(np.linalg.norm(v,axis=1,keepdims=True)+1e-10)
    return v,len(x)/sr


def dtw(a,b):
    C=cdist(a,b,'sqeuclidean');n,m=C.shape;D=np.full((n+1,m+1),np.inf);D[0,0]=0;back=np.zeros((n,m),np.uint8)
    for i in range(n):
        # Normalized-progress band limits pathological warps, not a verified musical alignment.
        lo=max(0,int((i/n-.3)*m));hi=min(m,int((i/n+.3)*m)+1)
        for j in range(lo,hi):
            choices=(D[i,j],D[i,j+1],D[i+1,j]);k=int(np.argmin(choices));D[i+1,j+1]=C[i,j]+choices[k];back[i,j]=k
    if not np.isfinite(D[n,m]):return None
    i,j=n-1,m-1;path=[]
    while i>=0 and j>=0:
        path.append((i,j));k=back[i,j]
        if k==0:i-=1;j-=1
        elif k==1:i-=1
        else:j-=1
    return path[::-1],float(D[n,m]/len(path))


def run(dataset):
    dataset=Path(dataset);root=dataset.parent;d=json.loads(dataset.read_text(encoding='utf-8'))
    # This filter is the same chroma definition as the frozen producer; no learned model is used.
    from axis7.multimodal.coordination_adapter import native
    bank=native()._CHF;experts={};out=[];torch.set_num_threads(2)
    for fragment in d['references']:
        prefix='First' if fragment in ('F1','F2') else 'Second'
        p=root/'audio'/f'{prefix}_Violin_{fragment}_Audio.wav';experts[fragment]=chroma(p,bank)
    for s in d['sequences']:
        e,es=experts[s['fragment']]
        for r in s['rows']:
            a,seconds=chroma(root/'audio'/r['audio']['file'],bank);aligned=dtw(a,e)
            record={'key':r['key'],'status':'coarse_estimate_only','note_level_verified':False,
                    'role':'audio-to-expert diagnostic, not PD truth or coordination output',
                    'learner_seconds':seconds,'expert_seconds':es}
            if aligned:
                path,cost=aligned;record['mean_chroma_cost']=cost
                # A sparse map for inspection; no invented note identifiers.
                record['anchors_seconds']=[[float(i/len(a)*seconds),float(j/len(e)*es)] for i,j in path[::max(1,len(path)//20)]]
            else:record['status']='alignment_failed'
            out.append(record);print('alignment diagnostic',r['key'],flush=True)
    p=root/'audio-alignment-estimates.json';p.write_text(json.dumps({'method':'coarse chroma DTW with normalized progress band',
        'n_recordings':len(out),'records':out,'confirmed_score_to_audio_alignment':False,
        'limits':['Full symbolic score still unavailable','Pauses, accompaniment and mixture may distort matching',
                  'Not an independent onset annotation','Must be reviewed before any event-level producer inference']},indent=2))
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',default='runtime/multimodal/dataset.json');a=p.parse_args();run(a.dataset)
