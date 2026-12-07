"""Independent stochastic simulator. No predictive model or torch is imported here."""
from __future__ import annotations
from dataclasses import dataclass,asdict
from pathlib import Path
import hashlib,json
import numpy as np
from scipy.special import expit
from ..contracts import digest
from . import VERSION
from .catalog import make_catalog

REGIMES={
 'A':dict(learning=0.,forgetting=0.,difficulty=.10,order=0.,drift=.02,missing=.02,noise_ms=3.,label='Persistence-dominant stable latent ability'),
 'B':dict(learning=1.,forgetting=0.,difficulty=.7,order=.2,drift=.1,missing=.03,noise_ms=6.,label='Progressive practice'),
 'C':dict(learning=.8,forgetting=.15,difficulty=.8,order=1.,drift=.35,missing=.05,noise_ms=7.,label='Interleaving, repetitions and fatigue'),
 'D':dict(learning=.3,forgetting=0.,difficulty=1.8,order=.1,drift=.1,missing=.03,noise_ms=5.,label='Structural exercise demand dominates'),
 'E':dict(learning=.4,forgetting=0.,difficulty=.6,order=.3,drift=1.5,missing=.04,noise_ms=5.,label='Persistent continuous timing drift'),
 'F':dict(learning=.8,forgetting=2.,difficulty=.7,order=.2,drift=.2,missing=.04,noise_ms=6.,label='Irregular practice and forgetting'),
 'G':dict(learning=.7,forgetting=.5,difficulty=.8,order=.3,drift=.3,missing=.4,noise_ms=25.,label='Noisy and capture-dependent missing observations'),
 'H':dict(learning=.8,forgetting=.6,difficulty=1.,order=.5,drift=.4,missing=.1,noise_ms=10.,label='OOD families and shifted test population')}

@dataclass(frozen=True)
class Config:
    regime:str='C'
    n_learners:int=800
    max_attempts:int=80
    seed:int=101
    population:str='train'
    catalog_seed:int=20261207
    tolerance_ms:float=80.
    trial_success_fraction:float=.6
    observation_missing:float|None=None
    observation_noise_ms:float|None=None


def _stream(seed,role):
    return np.random.default_rng(np.random.SeedSequence([seed,role]))


def generate(config:Config,output=None):
    if config.regime not in REGIMES or config.population not in ('train','validation','test','ood'):raise ValueError('Unknown simulation regime/population')
    if config.n_learners<1 or config.max_attempts<5:raise ValueError('Invalid population size/history')
    cfg=REGIMES[config.regime];N,T=config.n_learners,config.max_attempts
    missing=cfg['missing'] if config.observation_missing is None else config.observation_missing
    noise=cfg['noise_ms'] if config.observation_noise_ms is None else config.observation_noise_ms
    if not 0<=missing<=1 or noise<0:raise ValueError('Invalid observation process')
    catalog=make_catalog(config.catalog_seed);K=len(catalog);S=len(catalog[0]['features'])
    # Separate streams: changing observation noise/missingness cannot change truth.
    population_code={'train':0,'validation':100,'test':200,'ood':300}[config.population]
    r=_stream(config.seed,1+population_code);perf=_stream(config.seed,2+population_code)
    obs=_stream(config.seed,3+population_code);schedule=_stream(config.seed,4+population_code)
    theta=r.beta(2.5,2.5,size=(N,3))*.75+.12
    initial=theta.copy();rates=r.lognormal(-3.9,.55,size=(N,3));retention=r.lognormal(-4.3,.6,size=(N,3))
    floor=np.minimum(r.uniform(.06,.18,size=(N,3)),.9*theta)
    regularity=r.uniform(.2,2.5,size=N);fatigue_sensitivity=r.uniform(.05,.4,size=N)
    signed_bias=r.normal(0,16,size=N);drift=r.normal(0,1,size=N);fatigue=np.zeros(N);trace=np.zeros((N,3));exposure=np.zeros((N,3))
    # Length is exogenous, never determined by target or ability. Evaluation lengths stay fixed.
    lengths=(r.integers(max(5,T//2),T+1,size=N) if config.population=='train' else np.full(N,T)).astype(np.int16)
    ids=np.array([hashlib.sha256(f'{VERSION}:{config.seed}:{config.population}:{i}'.encode()).hexdigest()[:20] for i in range(N)])
    a={'exercise':np.zeros((N,T),np.int16),'result':np.zeros((N,T),np.float32),
       'score':np.zeros((N,T,S),np.float32),'score_mask':np.zeros((N,T),bool),
       'coord':np.zeros((N,T,8),np.float32),'coord_mask':np.zeros((N,T),bool),
       'quality':np.zeros((N,T),np.float32),'gap_days':np.zeros((N,T),np.float32),
       'timestamp_days':np.zeros((N,T),np.float32),'n_evaluated':np.zeros((N,T),np.int16),
       'lengths':lengths,'learner_ids':ids}
    truth={'skills':np.zeros((N,T,3),np.float32),'omitted_count':np.zeros((N,T),np.int16),
           'pitch_error_count':np.zeros((N,T),np.int16),'true_fraction':np.zeros((N,T),np.float32),
           'trial_success':np.zeros((N,T),np.uint8),'initial_skills':initial.astype(np.float32)}
    features=np.array([c['features'] for c in catalog]);demands=np.array([c['demands'] for c in catalog])
    nnotes=np.array([len(c['note_ids']) for c in catalog]);max_notes=int(nnotes.max())
    previous=np.full(N,-1);clock=np.zeros(N);examples=[]
    for t in range(T):
        gap=schedule.lognormal(-.5,1.,N)*regularity
        gap+=schedule.binomial(1,.08,N)*schedule.uniform(5,25,N)
        if t==0:gap[:]=0
        clock+=gap
        lo,hi=(48,64) if config.population=='ood' or (config.regime=='H' and config.population=='test') else (0,48)
        ex=schedule.integers(lo,hi,size=N)
        repeat=schedule.random(N)<.25
        if t:ex=np.where(repeat,previous,ex)
        previous=ex.copy();d=demands[ex];weights=d/(d.sum(1,keepdims=True)+1e-9)
        shift=1.5 if config.regime=='H' and config.population in ('test','ood') else 1.
        theta=floor+(theta-floor)*np.exp(-retention*cfg['forgetting']*shift*gap[:,None])
        fatigue=.65*fatigue+fatigue_sensitivity*np.exp(-gap)+r.normal(0,.03,N)
        contrast=(weights-trace/(trace.sum(1,keepdims=True)+1e-6))
        cost=cfg['order']*(np.abs(contrast).sum(1)*.08+fatigue*.15)
        drift=.94*drift+r.normal(0,.22,N)
        ability=theta[:,0]+.25*theta[:,1]-.15*cost
        demand=cfg['difficulty']*(.75*d[:,0]+.25*d[:,1])
        sigma=10+120*expit(4*(demand-ability))
        bias=signed_bias*(1-theta[:,0])+cfg['drift']*drift*35
        if config.regime=='H' and config.population in ('test','ood'):bias+=12
        offsets=bias[:,None]+perf.normal(size=(N,max_notes))*sigma[:,None]
        phase=np.linspace(-.5,.5,max_notes)
        offsets+=(1-theta[:,1,None])*perf.normal(0,28,(N,1))*phase[None]
        valid=np.arange(max_notes)[None]<nnotes[ex,None]
        omission_p=np.clip(.01+.13*expit(5*(d[:,2]-theta[:,2]))+.03*fatigue,0,.3)
        omitted=(perf.random((N,max_notes))<omission_p[:,None])&valid
        pitch_wrong=(perf.random((N,max_notes))<(.005+.10*expit(5*(d[:,2]-theta[:,2])))[:,None])&valid&~omitted
        correct=valid&~omitted&~pitch_wrong&(np.abs(offsets)<=config.tolerance_ms)
        y=correct.sum(1)/nnotes[ex]
        # Observation process has separate randomness and does not supply target labels.
        capture=np.clip(obs.beta(5,2,N)-.15*fatigue,0.05,1)
        dropout=np.clip(missing+.2*(1-capture),0,1)
        detected=valid&~omitted&(obs.random((N,max_notes))>dropout[:,None])
        observed_offsets=offsets+obs.normal(0,noise,(N,max_notes))
        cmask=(obs.random(N)>missing)&(detected.sum(1)>0)
        smask=obs.random(N)>missing*.7
        score=features[ex].copy()
        if config.regime=='G':score=np.maximum(0,score+obs.normal(0,.12,score.shape))
        C=np.zeros((N,8),np.float32)
        for i in np.flatnonzero(cmask):
            v=observed_offsets[i,detected[i]];med=np.median(v)
            C[i]=[med,np.abs(v).mean(),np.median(np.abs(v)),np.median(np.abs(v-med)),v.std(),
                  np.mean(np.abs(v)<=config.tolerance_ms),len(v)/nnotes[ex[i]],capture[i]]
        a['exercise'][:,t]=ex;a['result'][:,t]=y;a['score'][:,t]=np.where(smask[:,None],score,0)
        a['score_mask'][:,t]=smask;a['coord'][:,t]=C;a['coord_mask'][:,t]=cmask;a['quality'][:,t]=capture
        a['gap_days'][:,t]=gap;a['timestamp_days'][:,t]=clock;a['n_evaluated'][:,t]=nnotes[ex]
        truth['skills'][:,t]=theta;truth['omitted_count'][:,t]=omitted.sum(1);truth['pitch_error_count'][:,t]=pitch_wrong.sum(1)
        truth['true_fraction'][:,t]=y;truth['trial_success'][:,t]=(y>=config.trial_success_fraction)
        if t<3:
            for i in range(min(N,2)):
                c=catalog[int(ex[i])];n=int(nnotes[ex[i]])
                examples.append({'learner':str(ids[i]),'trial':t+1,'exercise':c['id'],'reference_revision':c['reference']['revision'],
                    'provenance':'synthetic','expected_note_ids':c['note_ids'],'expected_ms':c['expected_ms'],
                    'true_offset_ms':offsets[i,:n].tolist(),'true_omitted':omitted[i,:n].tolist(),
                    'true_pitch_wrong':pitch_wrong[i,:n].tolist(),'detected':detected[i,:n].tolist(),
                    'observed_offset_ms':observed_offsets[i,:n].tolist(),'true_fraction':float(y[i])})
        practice=weights*(1+.15*trace)
        gain=rates*cfg['learning']*practice*(1-theta)/(1+.01*exposure)
        transfer=.04*gain.sum(1,keepdims=True)
        theta=np.clip(theta+gain+transfer+r.normal(0,.003,(N,3)),.03,.98)
        trace=.8*trace+weights;exposure+=weights
    meta={'version':VERSION,'provenance':'SYNTHETIC','config':asdict(config),'regime_parameters':cfg,
          'config_sha256':digest(asdict(config)|{'regime':cfg}), 'catalog_sha256':digest(catalog),
          'roles':{'observations':'past results, observed notation, noisy timing, availability and synthetic calendar',
                   'truth':'latent skills, actual simulated event correctness, true omissions and pitch errors'},
          'primary_target':'next_true_correct_fraction','source_of_target':'simulated actual events, NOT detector observations or a neural model',
          'timing_sign':'positive = late; negative = early','note_tolerance_ms':config.tolerance_ms,
          'numbers_are':'experimental hypotheses, not fitted human musical parameters'}
    if output is not None:
        p=Path(output);p.mkdir(parents=True,exist_ok=True)
        if (p/'metadata.json').exists():raise ValueError('Never overwrite a generated population; choose a new output directory')
        np.savez_compressed(p/'observations.npz',**a);np.savez_compressed(p/'truth.npz',**truth)
        (p/'metadata.json').write_text(json.dumps(meta,indent=2));(p/'catalog.json').write_text(json.dumps(catalog))
        (p/'event-examples.json').write_text(json.dumps(examples,indent=2))
    return a,truth,meta,catalog,examples


def load_population(path,*,include_truth=False):
    p=Path(path);observed={k:v for k,v in np.load(p/'observations.npz',allow_pickle=False).items()}
    if include_truth:truth={k:v for k,v in np.load(p/'truth.npz',allow_pickle=False).items()}
    else:truth=None
    return observed,truth,json.loads((p/'metadata.json').read_text()),json.loads((p/'catalog.json').read_text())
