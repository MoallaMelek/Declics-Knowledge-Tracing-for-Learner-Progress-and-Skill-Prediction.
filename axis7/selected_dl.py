"""Opt-in connection for a reviewed MASTER DL architecture; never selects on test.

Does not alter musical_registry or the Pupitre learning loop. Domain/task and the
causal MASTER information contract must match; unrelated learner tasks abstain.
"""
import argparse,hashlib,json,os,shutil,sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence
from .data import ROOT

CONTRACT='shared-causal-window20-binary-identities-v1'
REGISTRY=ROOT/'artifacts/models/selected-dl'
FAMILIES=('TabM','EnhancedGRU')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def atomic(p,value):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8');os.replace(tmp,p)

class _Core(nn.Module):
    def __init__(self,f,c,n,h,d):
        super().__init__();self.item=nn.Embedding(n,8,padding_idx=0)
        self.encoder=nn.GRU(f+8,h,batch_first=True)
        self.output=nn.Sequential(nn.Linear(h+8+c+2,h),nn.Tanh(),nn.Linear(h,d))
class Enhanced(nn.Module):
    def __init__(self,f,c,n,h,d):super().__init__();self.core=_Core(f,c,n,h,d)
    def forward(self,x,items,context,query,lengths,last):
        core=self.core
        _,h=core.encoder(pack_padded_sequence(torch.cat([x,core.item(items)],-1),lengths.cpu(),batch_first=True,enforce_sorted=False))
        counts=x[torch.arange(len(x)),lengths-1,1:3]
        return core.output(torch.cat([h[-1],core.item(query),context,counts],-1))

def arrays(payload,meta):
    if set(payload)!={'x','items','context','query','lengths','last'}:raise ValueError('Expected six causal MASTER input fields only')
    for k in ('items','query','lengths'):
        raw=np.asarray(payload[k],dtype=float)
        if not np.isfinite(raw).all() or np.any(raw!=np.floor(raw)):raise ValueError('Integer identities/lengths required')
    d={k:np.asarray(v,dtype=np.int64 if k in ('items','query','lengths') else np.float32) for k,v in payload.items()}
    f=len(meta['normalizer']['xscale']);c=len(meta['normalizer']['contextscale']);n=len(d['x'])
    if not 1<=n<=32 or d['x'].shape!=(n,20,f) or d['items'].shape!=(n,20) or d['context'].shape!=(n,c):raise ValueError('MASTER dimensions mismatch')
    if any(d[k].shape!=(n,) for k in ('query','lengths','last')) or any(not np.isfinite(v).all() for v in d.values()):raise ValueError('Invalid aligned MASTER batch')
    if np.any((d['lengths']<1)|(d['lengths']>20)) or np.any(d['items']<0) or np.any(d['query']<0):raise ValueError('Invalid causal window')
    norm=meta['normalizer'];known=norm['known_items'];bits=norm['identity_bits']
    d['x']/=np.asarray(norm['xscale']);d['context']/=np.asarray(norm['contextscale'])
    d['items']=np.where(np.isin(d['items'],known),d['items'],0);d['query']=np.where(np.isin(d['query'],known),d['query'],0)
    mask=(np.arange(20)[None,:]<d['lengths'][:,None]).astype(np.float32)
    if np.any(d['x'][~mask.astype(bool)]!=0) or np.any(d['items'][~mask.astype(bool)]!=0):raise ValueError('Padding must be zero; no hidden future values')
    identity=((d['items'][...,None]>>np.arange(bits))&1).astype(np.float32)
    query=((d['query'][:,None]>>np.arange(bits))&1).astype(np.float32)
    d['flat']=np.concatenate([d['x'].reshape(n,-1),identity.reshape(n,-1),mask,d['context'],query,d['last'][:,None]],1).astype(np.float32)
    return d

def build(cp,meta):
    cfg=cp['config'];f=len(meta['normalizer']['xscale']);c=len(meta['normalizer']['contextscale']);d=len(cp['ym'])
    if cp['family']=='EnhancedGRU':return Enhanced(f,c,meta['n_items'],cfg['hidden'],d)
    if cp['family']!='TabM':raise ValueError('Only reviewed DL families may connect')
    vendor=ROOT/'vendor/tabm_official';sys.path.insert(0,str(vendor)) if str(vendor) not in sys.path else None
    import tabm,rtdl_num_embeddings
    b=meta['normalizer']['identity_bits'];width=20*f+20*b+20+c+b+1
    embedding=rtdl_num_embeddings.LinearReLUEmbeddings(width,4) if cfg['embedding'] else None
    return tabm.TabM.make(n_num_features=width,d_out=d,k=cfg['k'],d_block=cfg['width'],n_blocks=cfg['blocks'],dropout=.1,num_embeddings=embedding)

def connect(run,source,task,family,decision,registry=REGISTRY):
    run=Path(run);registry=Path(registry)
    if family not in FAMILIES or source not in ('singpad','yousician','amme','violin'):raise ValueError('Unsupported real source/family')
    if not decision.strip():raise ValueError('An explicit scientific selection rationale is required')
    protocol=read(run/'protocol.json')
    if protocol.get('common_info')!=CONTRACT or protocol.get('selection')!='mean validation primary across three initializations for each neural config; no test access in selection':raise ValueError('Unsupported benchmark protocol')
    cases=[j for j in read(run/'plan.json')['cases'] if j['dataset']==source and j['task']==task]
    expected=11 if source=='violin' else 20
    if len(cases)!=expected:raise ValueError('Incomplete declared real-source plan')
    # Every relevant real-source fold must be complete; unrelated datasets may still run.
    for case in cases:
        folder=run/'cases'/source/task/f"fold-{case['fold']:02d}"
        marker=read(folder/'complete.json')
        if marker['implementation']!=protocol['implementation'] or marker['environment']!=protocol['environment']:raise ValueError('Fold protocol/environment mismatch')
        for name in ('TabM','EnhancedGRU','RandomForest','HistGradientBoosting','CatBoost','XGBoost','LogisticRegression' if task=='success' else 'Ridge'):
            result=read(folder/name/'result.json')
            if result['case_hash']!=marker['case_hash'] or result['implementation']!=protocol['implementation'] or result['environment']!=protocol['environment'] or sha(folder/name/'test.npz')!=result['predictions_sha256']:raise ValueError('Invalid completed fold evidence')
    # A fixed representative fold/init, NEVER the one with the best test score.
    folder=run/'cases'/source/task/'fold-00';meta=read(folder/'case.json');selection=read(folder/family/'selection.json')
    if meta['representation']!=CONTRACT or meta['case_hash']!=selection['case_hash']:raise ValueError('Input/selection revision mismatch')
    best=min(selection['validation_scores'],key=lambda r:(r['score'],r['config']))['config']
    if selection['selected_config']!=best:raise ValueError('Configuration was not selected on validation')
    init=protocol['initialization_seeds'][0];candidate=folder/family/f'config-{best}'/f'init-{init}'
    receipt=read(candidate/'complete.json')
    if sha(candidate/'model.pt')!=receipt['checkpoint_sha256'] or sha(candidate/'validation.npy')!=receipt['validation_sha256']:raise ValueError('Checkpoint or validation cache changed')
    cp=torch.load(candidate/'model.pt',map_location='cpu',weights_only=True)
    if cp['family']!=family or cp['signature']!=receipt['signature'] or cp['config']!=selection['config']:raise ValueError('Checkpoint identity mismatch')
    model=build(cp,meta);model.load_state_dict(cp['state'],strict=True)
    if any(not torch.isfinite(v).all() for v in cp['state'].values()):raise ValueError('Nonfinite weights')
    identifier=f'{source}-{task}-{family}-{receipt["checkpoint_sha256"][:12]}'
    target=registry/identifier
    if target.exists():raise ValueError('Immutable selection already exists; keep it or select a different candidate')
    target.mkdir(parents=True)
    shutil.copyfile(candidate/'model.pt',target/'model.pt');atomic(target/'case.json',meta)
    entry=dict(id=identifier,source=source,task=task,family=family,checkpoint_sha256=receipt['checkpoint_sha256'],contract=CONTRACT,
               fold=0,initialization_seed=init,selection='validation_only; fixed fold0 and first initialization',decision=decision,
               role='source_benchmark_research_only',real_learner_product_eligible=False,scientific_superiority='not inferred from technical connection',
               protocol_sha256=sha(run/'protocol.json'),implementation=protocol['implementation'])
    entry['case_sha256']=sha(target/'case.json')
    atomic(target/'selection.json',entry)
    active=read(registry/'active.json') if (registry/'active.json').exists() else {};active[source+'/'+task]=identifier
    atomic(registry/'active.json',active);return entry

def selected(source,task,registry=REGISTRY):
    registry=Path(registry)
    if not (registry/'active.json').exists():return None
    identifier=read(registry/'active.json').get(source+'/'+task)
    if not identifier:return None
    if Path(identifier).name!=identifier or identifier in ('.','..'):raise ValueError('Invalid selection path')
    folder=registry/identifier;entry=read(folder/'selection.json')
    if entry['source']!=source or entry['task']!=task or sha(folder/'model.pt')!=entry['checkpoint_sha256'] or sha(folder/'case.json')!=entry['case_sha256']:raise ValueError('Selected checkpoint integrity failed')
    return folder,entry

def predict(source,task,payload,contract,registry=REGISTRY):
    current=selected(source,task,registry)
    if current is None:return dict(eligibility={'status':'abstained','reason':'No reviewed DL model connected for this source/task'},value=None)
    folder,entry=current
    if contract!=CONTRACT:raise ValueError('Incompatible causal information contract')
    meta=read(folder/'case.json');d=arrays(payload,meta)
    cp=torch.load(folder/'model.pt',map_location='cpu',weights_only=True);model=build(cp,meta);model.load_state_dict(cp['state'],strict=True);model.eval()
    with torch.inference_mode():
        raw=model(torch.from_numpy(d['flat'])) if entry['family']=='TabM' else model(*[torch.from_numpy(d[k]) for k in ('x','items','context','query','lengths','last')])
        if raw.ndim==2:raw=raw[:,None,:]
        result=(raw.sigmoid() if task=='success' else raw).mean(1).numpy()*np.array(cp['ys'])+np.array(cp['ym'])
    result=np.maximum(result,0) if meta['upper'] is None else np.clip(result,0,meta['upper'])
    return dict(eligibility={'status':'ok','reason':'Compatible source benchmark input only'},value=result.tolist(),uncertainty=None,
                source=entry,quantity='p_success' if task=='success' else task,trained_on='human',modalities={'used':['historical_source_features'],'missing':[]},
                limitation='Not eligible for unrelated Pupitre exercises; not a proof of scientific superiority')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run');p.add_argument('--source',required=True);p.add_argument('--task',required=True)
    p.add_argument('--family',choices=FAMILIES,required=True);p.add_argument('--decision',required=True)
    a=p.parse_args();print(json.dumps(connect(a.run,a.source,a.task,a.family,a.decision),indent=2))
