"""Standalone DÉCLIC synthetic final benchmark. No production imports or writes."""
from pathlib import Path
import argparse, copy, hashlib, json, math, os, platform, random, time, sys
import numpy as np
import pandas as pd
import torch
from torch import nn
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (log_loss, brier_score_loss, roc_auc_score, accuracy_score,
                             balanced_accuracy_score, f1_score, roc_curve)
from sklearn.calibration import calibration_curve
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from axis7 import learning_catalog as cat, learning_model as elo, sim_learners as sim
from axis7.base_gru import EnhancedGRU

SKILLS = sim.SKILLS
K = len(SKILLS)
NAMES = ['Elo', 'EnhancedGRU', 'TimeAwareGRU', 'MultimodalGRU']
ALL = NAMES + ['ML_all']
SCORE_NAMES = ['density', 'rhythm_complexity', 'small_intervals', 'large_intervals', 'duration_cv', 'musical_difficulty', 'nuisance']
COORD_NAMES = ['signed_offset_ms', 'absolute_offset_ms', 'dispersion_ms', 'within_tolerance', 'attack_irregularity', 'previous_change_ms', 'age_days']
TIME_NAMES = ['log_gap_days', 'log_skill_gap_days', 'log_practice_frequency']
plt.rcParams.update({'figure.dpi': 120, 'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})


def write(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    temp.replace(path)


def seed_all(seed):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def score_features(served, level, rng):
    """Only the public stimulus, no expected answer or learner state."""
    events = served.get('audio', [])
    ts = np.array([e.get('t', 0.) for e in events], dtype=float)
    dur = np.array([e.get('d', .5) for e in events], dtype=float)
    notes = np.array([e.get('midi', 69+12*math.log2(max(e.get('hz', 440), 1)/440)) for e in events if 'click' not in e])
    intervals = np.abs(np.diff(notes)); iois = np.diff(np.unique(ts))
    density = len(events) / max(1., float(np.max(ts+dur)) if len(ts) else 1.)
    rhythm = float(np.std(iois)/(np.mean(iois)+.01)) if len(iois) else 0.
    cv = float(np.std(dur)/(np.mean(dur)+.01)) if len(dur) else 0.
    small = float(np.mean(intervals<=2)) if len(intervals) else 0.
    large = float(np.mean(intervals>=7)) if len(intervals) else 0.
    return np.array([density, rhythm, small, large, cv, (level-1)/4, rng.normal()], np.float32) + rng.normal(0,.06,7)


def coordination(learner, rng, bias, prior_abs):
    """No y used. Simulated sensor reading from motor precision; an observation hypothesis."""
    sigma = 1000 * (.6*learner.sigma('pulsation') + .4*learner.sigma('rythme'))
    offsets = rng.normal(bias, max(5., sigma), size=16) + rng.normal(0, 8, 16)
    absolute = float(np.mean(np.abs(offsets)))
    return np.array([np.mean(offsets), absolute, np.std(offsets), np.mean(np.abs(offsets)<80),
                     np.std(np.diff(offsets)), 0. if prior_abs is None else absolute-prior_abs, 0.], np.float32)


def generate(n, low, high, seed, oracle_per_learner=3, oracle_samples=48, capture=False):
    """Source simulator A, no outcome-defined target formula and no scenario selection."""
    pop = sim.make_population(n, 'A', seed)
    data, probes = {}, []
    exercises = list(cat.EXERCISE_BY_ID)
    for li, learner in enumerate(pop):
        rng = np.random.default_rng(seed+li*1009)
        rr = random.Random(seed+li*1009)
        response_rng = random.Random(seed+li*1009+333333)
        sensor_rng = np.random.default_rng(seed+li*1009+777777)
        clock = 0.; last_skill = {}; last_coord = None; last_coord_at = None; last_coord_idx = -1
        bias = sensor_rng.normal(0,25); device_rate = sensor_rng.uniform(.4,.9)
        beginner = np.mean([learner.ability(s) for s in SKILLS]) < .25
        length = int(rng.integers(low,high+1)); rows = []
        oracle_steps = set(np.linspace(0,length-1,oracle_per_learner,dtype=int))
        for t in range(length):
            gap = float(rng.uniform(3,16) if rng.random()<learner.break_rate else
                        rng.uniform(.4,2.5) if t%8==0 else rng.uniform(.001,.012))
            if t==0: gap=0.
            learner.rest(gap)
            if gap>.1: learner.start_session()
            clock += gap
            exercise = rr.choice(exercises)
            levels = cat.EXERCISE_BY_ID[exercise]['levels']
            level = rr.randint(1,len(levels))
            served, answer = cat.generate(exercise,level,rr)
            skill = cat.EXERCISE_BY_ID[exercise]['skill']; k=SKILLS.index(skill)
            item = dict(exercise=exercise,level=level,served=served,skill=skill)
            sc = score_features(served,level,sensor_rng)
            smask = sensor_rng.random()>.22
            if not smask: sc[:]=np.nan
            c = np.full(7,np.nan,np.float32) if last_coord is None else last_coord.copy()
            if last_coord is not None: c[-1] = clock-last_coord_at
            cents = (served.get('detail') or {}).get('cents')
            oracle = None
            if t in oracle_steps:
                oracle = sim.true_success_probability(learner,item,answer,random.Random(seed+li*7919+t),samples=oracle_samples)
            row = dict(learner=learner.sim_id,t=t,time=clock,gap=gap,skill_gap=clock-last_skill.get(skill,clock),
                       frequency=t/(clock+1),exercise=exercise,level=level,skill=skill,k=k,cents=cents,
                       key=f'{exercise}@{level}',score=sc,coord=c,coord_source=last_coord_idx,
                       beginner=bool(beginner),oracle=oracle)
            if capture and t==length-1:
                probes.append(dict(rows=copy.deepcopy(rows),query=copy.deepcopy(row),state=copy.deepcopy(learner),
                                   item=copy.deepcopy(item),answer=copy.deepcopy(answer)))
            response,_ = sim.respond(learner,item,response_rng)
            result = cat.evaluate(exercise,level,served,answer,response)
            row['y']=int(result['correct']); rows.append(row)
            # Stored only AFTER row t is built. Never feed current coordination to current target.
            if sensor_rng.random()<device_rate and skill in ('pulsation','rythme','reproduction'):
                last_coord = coordination(learner,sensor_rng,bias,None if last_coord is None else last_coord[1])
                last_coord_at=clock;last_coord_idx=t
            learner.practise(skill,bool(row['y']),True)
            last_skill[skill]=clock
        data[learner.sim_id]=rows
    return data, probes


def split(data):
    ids = np.array(sorted(data)); np.random.default_rng(42).shuffle(ids)
    a=int(.7*len(ids));b=int(.85*len(ids))
    out=dict(train=ids[:a].tolist(),validation=ids[a:b].tolist(),test=ids[b:].tolist())
    assert not (set(out['train'])&set(out['test']) or set(out['train'])&set(out['validation']) or set(out['test'])&set(out['validation']))
    assert set(sum(out.values(),[]))==set(data)
    return out


def fit_vocab(data, ids):
    keys = sorted({r['key'] for i in ids for r in data[i]})
    return {s:j+1 for j,s in enumerate(keys)}


def encode(rows, vocab):
    """Same causal 4*K base representation and query item structure as EnhancedGRU."""
    T=len(rows);x=np.zeros((T,4*K),np.float32);pi=np.zeros(T,np.int64);ci=pi.copy()
    diff=np.zeros((T,2),np.float32);extra=np.zeros((T,19),np.float32)
    succ=np.zeros(K);fail=succ.copy();previous=np.zeros(2*K);prev_id=0;prev_diff=0.
    for t,r in enumerate(rows):
        x[t]=np.r_[previous,np.log1p(succ),np.log1p(fail)]
        ci[t]=vocab.get(r['key'],0);pi[t]=prev_id
        d=elo.difficulty(r['exercise'],r['level'],r.get('cents'))
        diff[t]=[prev_diff,d]
        timef=np.log1p([r['gap'],r['skill_gap'],r['frequency']])
        masks=[float(np.isfinite(r['score']).all()),float(np.isfinite(r['coord']).all())]
        extra[t]=np.r_[timef,r['score'],r['coord'],masks]
        # Update exclusively after current inputs are complete.
        previous=np.zeros(2*K);previous[r['k']+r['y']*K]=1
        succ[r['k']]+=r['y'];fail[r['k']]+=1-r['y']
        prev_id=ci[t];prev_diff=d
    return dict(x=x,pi=pi,ci=ci,diff=diff,extra=extra,k=np.array([r['k'] for r in rows],np.int64),
                y=np.array([r['y'] for r in rows],np.float32))


def fit_normalizer(encoded,ids):
    a=np.concatenate([encoded[i]['extra'][:,:17] for i in ids])
    mean=np.nanmean(a,axis=0);sd=np.nanstd(a,axis=0)
    return dict(mean=np.nan_to_num(mean).tolist(),std=np.where(np.isfinite(sd)&(sd>1e-5),sd,1).tolist())


def tensorize(encoded,ids,normalizer,device):
    B=len(ids);T=max(len(encoded[i]['y']) for i in ids)
    spec={'x':((B,T,4*K),torch.float32),'pi':((B,T),torch.long),'ci':((B,T),torch.long),
          'diff':((B,T,2),torch.float32),'extra':((B,T,19),torch.float32),
          'k':((B,T),torch.long),'y':((B,T),torch.float32),'mask':((B,T),torch.bool)}
    out={k:torch.zeros(shape,dtype=dtype,device=device) for k,(shape,dtype) in spec.items()}
    for j,i in enumerate(ids):
        d=encoded[i];n=len(d['y']);out['mask'][j,:n]=True
        for key in d:
            a=d[key].copy()
            if key=='extra':
                a[:,:17]=(a[:,:17]-np.asarray(normalizer['mean']))/np.asarray(normalizer['std'])
                a=np.nan_to_num(a,nan=0.,posinf=0.,neginf=0.)
            out[key][j,:n]=torch.as_tensor(a,device=device)
    return out


class ExtendedGRU(EnhancedGRU):
    """Exact base class, trainable time/music projections concatenated before GRU.

    Time-aware uses covariates, no claimed hidden-state decay: fused GRU keeps the
    T4 budget predictable. The separate legacy GRUCell decay is not copied to this base.
    """
    def __init__(self,item_count,mode='time',hidden=48):
        super().__init__(K,item_count,hidden,256);self.mode=mode
        self.time_projection=nn.Sequential(nn.Linear(3,8),nn.Tanh())
        width=8
        if mode=='multi':
            self.score_projection=nn.Sequential(nn.Linear(8,8),nn.Tanh())
            self.coord_projection=nn.Sequential(nn.Linear(8,8),nn.Tanh());width+=16
        self.encoder=nn.GRU(4*K+13+width,hidden,batch_first=True)
        self.output=nn.Sequential(nn.Linear(hidden+12+1+2*K+width,hidden),nn.ReLU(),nn.Linear(hidden,K))

    def forward(self,x,previous_item,current_item,difficulty,extra):
        z=[self.time_projection(extra[:,:,:3])]
        if self.mode=='multi':
            sm=extra[:,:,17:18];cm=extra[:,:,18:19]
            z += [self.score_projection(torch.cat([extra[:,:,3:10],sm],-1)),
                  self.coord_projection(torch.cat([extra[:,:,10:17],cm],-1))]
        z=torch.cat(z,-1)
        memory=torch.cat([x,self.item(previous_item),difficulty[:,:,:1],z],-1)
        hidden,_=self.encoder(memory)
        return self.output(torch.cat([hidden,self.item(current_item),difficulty[:,:,1:],x[:,:,2*K:],z],-1))


def new_model(name,item_count):
    return EnhancedGRU(K,item_count,48,256) if name=='EnhancedGRU' else ExtendedGRU(item_count,'time' if name=='TimeAwareGRU' else 'multi')


def forward(model,d):
    args=[d['x'],d['pi'],d['ci'],d['diff']]
    if isinstance(model,ExtendedGRU):args.append(d['extra'])
    all_logits=model(*args)
    return all_logits.gather(-1,d['k'].unsqueeze(-1)).squeeze(-1)


def sync(device):
    if device.type=='cuda':torch.cuda.synchronize()


def predict(model,tensors,batch=64):
    model.eval();result=[]
    with torch.no_grad():
        for lo in range(0,len(tensors['y']),batch):
            d={k:v[lo:lo+batch] for k,v in tensors.items()}
            p=forward(model,d).sigmoid()
            for row,mask in zip(p,d['mask']):result.append(row[mask].cpu().numpy())
    return np.concatenate(result)


def train(name,seed,tr,va,item_count,out,epochs,deadline,device):
    seed_all(seed);model=new_model(name,item_count).to(device)
    optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.001)
    best=float('inf');stale=0;curves=[];start=time.monotonic()
    run=out/f'{name}_{seed}';run.mkdir(parents=True,exist_ok=True)
    # No fp16: small fused GRUs are stable in float32 on T4.
    for epoch in range(1,epochs+1):
        if epoch>1 and time.monotonic()>deadline:break
        sync(device);epoch_start=time.monotonic()
        model.train();order=torch.randperm(len(tr['y']),device=device);total=0.;count=0
        for lo in range(0,len(order),64):
            if epoch>1 and time.monotonic()>deadline:break
            idx=order[lo:lo+64];d={k:v[idx] for k,v in tr.items()}
            optimizer.zero_grad(set_to_none=True)
            logits=forward(model,d);loss=nn.functional.binary_cross_entropy_with_logits(logits[d['mask']],d['y'][d['mask']])
            if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
            loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step()
            n=int(d['mask'].sum());total+=float(loss.detach())*n;count+=n
        vp=predict(model,va);vy=va['y'][va['mask']].cpu().numpy()
        sync(device)
        val=float(log_loss(vy,vp,labels=[0,1]));curves.append(dict(epoch=epoch,train=total/max(count,1),validation=val,seconds=time.monotonic()-epoch_start))
        if val<best-1e-5:
            best=val;stale=0
            state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
            torch.save(state,run/'best.pt')
        else:stale+=1
        write(run/'learning.json',curves)
        print(f'{name} seed={seed} epoch={epoch} train={curves[-1]["train"]:.5f} val={val:.5f}',flush=True)
        if stale>=4:break
    model.load_state_dict(torch.load(run/'best.pt',map_location=device,weights_only=True))
    elapsed=time.monotonic()-start
    write(run/'config.json',dict(name=name,seed=seed,hidden=48,item_count=item_count,K=K,context=256,
                                epochs=len(curves),validation_logloss=best,train_seconds=elapsed,
                                parameters=sum(p.numel() for p in model.parameters()),dtype='float32',
                                selected_by='validation_logloss',synthetic=True))
    return model,elapsed


def elo_predictions(data,ids):
    """Incremental exact replay update; equivalent to original replay, without O(T²)."""
    predictions=[]
    for i in ids:
        states={}
        for r in data[i]:
            s=states.setdefault(r['skill'],dict(theta=0.,n=0))
            chance=elo.item_chance(r['exercise'],r['level'])
            p=chance+(1-chance)*elo.sigmoid(s['theta']-elo.difficulty(r['exercise'],r['level'],r.get('cents')))
            predictions.append(p)
            s['theta']+=elo.A/(1+elo.B*s['n'])*(r['y']-p);s['n']+=1
    return np.array(predictions)


def flat_features(data,ids,encoded,norm,vocab):
    t=tensorize(encoded,ids,norm,torch.device('cpu'));features=[]
    # All modalities, exact item/skill one-hot, causal counts and recent 5/10 rates.
    for j,i in enumerate(ids):
        rows=data[i];n=len(rows);rates=[]
        for r in range(n):
            rates.append([np.mean([a['y'] for a in rows[max(0,r-w):r]]) if r else .5 for w in (5,10)])
        features.append(np.c_[t['x'][j,:n].numpy(),np.eye(len(vocab)+1)[t['ci'][j,:n].numpy()],
                               np.eye(K)[t['k'][j,:n].numpy()],t['diff'][j,:n].numpy(),
                               t['extra'][j,:n].numpy(),rates,np.log1p(np.arange(n))])
    return np.concatenate(features).astype(np.float32)


def metrics(y,p):
    p=np.clip(p,1e-6,1-1e-6);b=p>=.5
    bins=np.minimum((p*10).astype(int),9);ece=0.
    for j in range(10):
        m=bins==j
        if m.any():ece+=m.mean()*abs(y[m].mean()-p[m].mean())
    return dict(logloss=float(log_loss(y,p,labels=[0,1])),brier=float(brier_score_loss(y,p)),
                auc=float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,
                accuracy=float(accuracy_score(y,b)),balanced_accuracy=float(balanced_accuracy_score(y,b)),
                f1=float(f1_score(y,b,zero_division=0)),ece=float(ece),n=len(y))


def metadata(data,ids):
    return pd.DataFrame([dict(learner=i,t=r['t'],y=r['y'],gap=r['gap'],beginner=r['beginner'],
                              missing=not(np.isfinite(r['score']).all() and np.isfinite(r['coord']).all()),
                              oracle=r['oracle']) for i in ids for r in data[i]])


def check_causality(data,vocab):
    rows=copy.deepcopy(next(iter(data.values())));base=encode(rows,vocab)
    at=min(9,len(rows)-2);rows[at]['y']=1-rows[at]['y']
    alt=encode(rows,vocab)
    for key in ('x','pi','ci','diff','extra'):
        np.testing.assert_allclose(base[key][:at+1],alt[key][:at+1],equal_nan=True)
    assert not np.array_equal(base['x'][at+1],alt['x'][at+1])
    # Suffix mutation cannot change a prefix. Historical coordination source index always < t.
    rows=copy.deepcopy(next(iter(data.values())))
    for r in rows[at+1:]:r['y']=1-r['y'];r['score'][:]=999
    alt=encode(rows,vocab)
    for key in ('x','pi','ci','diff','extra'):
        np.testing.assert_allclose(base[key][:at+1],alt[key][:at+1],equal_nan=True)
    for rows in data.values():
        assert all(r['coord_source']<r['t'] for r in rows)
        assert all(b['time']>a['time'] for a,b in zip(rows,rows[1:]))
    # Incremental Elo exactly equals the original replay recurrence.
    rows=next(iter(data.values()));h=[]
    pp=elo_predictions({'a':rows},['a'])
    for j,r in enumerate(rows):
        state=elo.replay(h).get(r['skill'],dict(theta=0.,n=0))
        c=elo.item_chance(r['exercise'],r['level'])
        expected=c+(1-c)*elo.sigmoid(state['theta']-elo.difficulty(r['exercise'],r['level'],r.get('cents')))
        assert abs(expected-pp[j])<1e-10
        h.append(dict(skill=r['skill'],exercise=r['exercise'],level=r['level'],cents=r['cents'],correct=bool(r['y'])))
    return dict(label_shift=True,future_suffix=True,coordination_strictly_prior=True,elo_exact_replay=True)


def smoke(out,device):
    start=time.monotonic();d,_=generate(40,22,30,991,1,8);sp=split(d);v=fit_vocab(d,sp['train'])
    en={i:encode(r,v) for i,r in d.items()};norm=fit_normalizer(en,sp['train'])
    checks=check_causality(d,v)
    ts={s:tensorize(en,sp[s],norm,device) for s in ('train','validation','test')}
    timings={}
    for name in NAMES[1:]:
        model,_=train(name,991,ts['train'],ts['validation'],len(v)+1,out/'smoke',2,time.monotonic()+120,device)
        p=predict(model,ts['test']);assert len(p)==sum(len(d[i]) for i in sp['test']) and np.isfinite(p).all()
        timings[name]=json.loads((out/'smoke'/f'{name}_991'/'learning.json').read_text())[-1]['seconds']
    assert np.isfinite(elo_predictions(d,sp['test'])).all()
    xf=flat_features(d,sp['train'],en,norm,v);yf=np.concatenate([en[i]['y'] for i in sp['train']])
    ml=HistGradientBoostingClassifier(max_iter=3,min_samples_leaf=10).fit(xf,yf)
    assert np.isfinite(ml.predict_proba(xf)).all()
    checks.update(tensor_shapes=True,four_models=True,ml_control=True,normalizer_train_only=True)
    write(out/'smoke.json',dict(checks=checks,timings=timings,seconds=time.monotonic()-start))
    return timings,time.monotonic()-start


def plots(pred,summary,out,subgroups,cf):
    folder=out/'figures';folder.mkdir(exist_ok=True)
    def save(name):
        plt.tight_layout();plt.savefig(folder/f'{name}.png',bbox_inches='tight');plt.close()
    means=summary.groupby('model')[['logloss','brier']].mean().reindex(ALL)
    fig,axes=plt.subplots(1,2,figsize=(12,4))
    for ax,key in zip(axes,['logloss','brier']):
        means[key].plot.bar(ax=ax,color=['#718096','#3182ce','#805ad5','#059669','#dd6b20']);ax.set_title(key+' — moins = mieux');ax.tick_params(axis='x',rotation=25)
    save('01_logloss_brier')
    fig,axes=plt.subplots(1,3,figsize=(15,4))
    for ax,name in zip(axes,NAMES[1:]):
        for path in sorted(out.glob(f'{name}_*/learning.json')):
            records=json.loads(path.read_text());s=path.parent.name.split('_')[-1]
            ax.plot([r['epoch'] for r in records],[r['train'] for r in records],label=f'train {s}')
            ax.plot([r['epoch'] for r in records],[r['validation'] for r in records],linestyle='--',label=f'val {s}')
        ax.set_title(name);ax.set_xlabel('Époque');ax.set_ylabel('Log-loss');ax.legend(fontsize=8)
    save('02_learning')
    # Plot mean predictions across initialization seeds on identical rows, not test-selected member.
    avg=pred.groupby(['learner','t'],sort=False).agg({**{m:'mean' for m in ALL},'y':'first','oracle':'first'}).reset_index()
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    for name in ALL:
        fpr,tpr,_=roc_curve(avg.y,avg[name]);axes[0].plot(fpr,tpr,label=name)
        obs,pp=calibration_curve(avg.y,avg[name],n_bins=10,strategy='quantile');axes[1].plot(pp,obs,'o-',label=name)
    for ax in axes:ax.plot([0,1],[0,1],'k--',alpha=.4);ax.legend(fontsize=8)
    axes[0].set(xlabel='Taux faux positifs',ylabel='Taux vrais positifs',title='ROC — moyenne des initialisations')
    axes[1].set(xlabel='Probabilité prédite',ylabel='Réussite observée',title='Calibration — moyenne des initialisations')
    save('03_roc_calibration')
    # This is descriptive aggregation, never used for selection.
    avg['position_bin']=(avg.t//10)*10
    z=avg.groupby('position_bin')[['y']+ALL].mean()
    plt.figure(figsize=(11,4));plt.plot(z.index,z.y,'k--',linewidth=3,label='Réussite observée')
    for name in ALL:plt.plot(z.index,z[name],label=name)
    plt.xlabel('Nombre de tentatives antérieures');plt.ylabel('Probabilité / fréquence');plt.title('Prédictions et performances observées');plt.legend(fontsize=8)
    save('04_observed')
    for slices,filename,title in [(['short','medium','long'],'05_history','Longueur de l’historique'),
                                 (['complete','missing'],'06_missing','Disponibilité des modalités'),
                                 (['beginner','inactive'],'07_slices','Débutants et retour après inactivité')]:
        table=subgroups[subgroups['slice'].isin(slices)].groupby(['slice','model']).logloss.mean().unstack().reindex(index=slices,columns=ALL)
        table.plot.bar(figsize=(11,4));plt.ylabel('Log-loss — moins = mieux');plt.title(title);plt.xticks(rotation=0)
        plt.legend(loc='center left',bbox_to_anchor=(1.01,.5),fontsize=9);plt.xlabel('Sous-groupe')
        save(filename)
    if len(cf):
        fig,axes=plt.subplots(1,3,figsize=(15,4))
        for ax,factor in zip(axes,['answers','gap','coordination']):
            sub=cf[cf.factor==factor]
            for name in ALL:
                z=sub.groupby('condition',sort=False)[name].mean();ax.plot(z.index,z.values,'o-',label=name)
            z=sub.groupby('condition',sort=False).oracle.mean();ax.plot(z.index,z.values,'k--',linewidth=2,label='Oracle MC')
            ax.set_title(factor);ax.set_ylabel('Probabilité moyenne');ax.tick_params(axis='x',rotation=25)
        axes[-1].legend(fontsize=8);save('08_counterfactuals')
    # Model increments are paired per seed; positive means gain in logloss.
    pivot=summary.pivot(index='seed',columns='model',values='logloss')
    gains=pd.DataFrame({'Temps : Enhanced−Time':pivot.EnhancedGRU-pivot.TimeAwareGRU,
                        'Musique : Time−Multi':pivot.TimeAwareGRU-pivot.MultimodalGRU,
                        'Architecture : ML−Multi':pivot.ML_all-pivot.MultimodalGRU})
    gains.mean().plot.barh(figsize=(10,4),color='#059669');plt.axvline(0,color='black');plt.xlabel('Réduction de Log-loss ; positif = favorable');plt.title('Apports incrémentaux — interprétation limitée au protocole')
    save('09_incremental')


def counterfactuals(probes,models,ml,vocab,norm,device,seed):
    records=[]
    for j,probe in enumerate(probes):
        history=probe['rows'];q=copy.deepcopy(probe['query']);q['y']=0
        # Same next question and true hidden state for all response/sensor edits.
        oracle=sim.true_success_probability(probe['state'],probe['item'],probe['answer'],random.Random(700+j),samples=192)
        scenarios=[]
        for count in (5,10):
            for y in (0,1):
                h=copy.deepcopy(history)
                for r in h[-count:]:r['y']=y
                scenarios.append(('answers',f'{count}_{"correct" if y else "wrong"}',h,copy.deepcopy(q),oracle))
        for days in (0,7,21):
            query=copy.deepcopy(q);query['gap']+=days;query['skill_gap']+=days
            query['time']+=days;query['frequency']=len(history)/(query['time']+1)
            if np.isfinite(query['coord']).all():query['coord'][-1]+=days
            state=copy.deepcopy(probe['state']);state.rest(days)
            if days>.1:state.start_session()
            truth=sim.true_success_probability(state,probe['item'],probe['answer'],random.Random(700+j),samples=192)
            scenarios.append(('gap',str(days)+'d',history,query,truth))
        for quality in ('precise','noisy','missing'):
            h=copy.deepcopy(history);query=copy.deepcopy(q)
            # Edit only prior sensor observations made available in the final 10 steps.
            for r in h[-10:]+[query]:
                if quality=='missing':r['coord'][:]=np.nan
                elif np.isfinite(r['coord']).all():
                    factor=.5 if quality=='precise' else 1.5
                    r['coord'][[0,1,2,4,5]]*=factor
                    r['coord'][3]=np.clip(r['coord'][3]+(.1 if quality=='precise' else -.1),0,1)
            scenarios.append(('coordination',quality,h,query,oracle))
        for factor,condition,h,query,truth in scenarios:
            rows=h+[query];d={'q':rows};en={'q':encode(rows,vocab)};tensor=tensorize(en,['q'],norm,device)
            rec=dict(seed=seed,probe=j,factor=factor,condition=condition,oracle=truth,Elo=float(elo_predictions(d,['q'])[-1]))
            for name,model in models.items():rec[name]=float(predict(model,tensor)[-1])
            rec['ML_all']=float(ml.predict_proba(flat_features(d,['q'],en,norm,vocab)[-1:])[:,1][0])
            records.append(rec)
    return records


def bootstrap(pred,out):
    records=[]
    # Average per-attempt losses across seeds, then cluster by held-out learner.
    for other in ['Elo','EnhancedGRU','TimeAwareGRU','ML_all']:
        y=pred.y.to_numpy();a=np.clip(pred[other].to_numpy(),1e-6,1-1e-6);b=np.clip(pred.MultimodalGRU.to_numpy(),1e-6,1-1e-6)
        delta=-(y*np.log(a)+(1-y)*np.log1p(-a))+(y*np.log(b)+(1-y)*np.log1p(-b))
        x=pd.DataFrame({'learner':pred.learner,'delta':delta}).groupby('learner').agg(total=('delta','sum'),n=('delta','size'))
        rng=np.random.default_rng(909);draws=rng.integers(0,len(x),size=(500,len(x)))
        values=x.total.to_numpy()[draws].sum(1)/x.n.to_numpy()[draws].sum(1)
        records.append(dict(comparator=other,logloss_gain=float(delta.mean()),ci_low=float(np.quantile(values,.025)),ci_high=float(np.quantile(values,.975)),clusters=len(x)))
    result=pd.DataFrame(records);result.to_csv(out/'paired_bootstrap.csv',index=False);return result


def main(args):
    start=time.monotonic();out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    device=torch.device('cuda' if torch.cuda.is_available() and not args.cpu else 'cpu')
    torch.set_num_threads(2)
    write(out/'status.json',dict(status='running',synthetic=True))
    protocol=dict(dataset_seed=20261209,split_seed=42,initializations=[42,83],n=1000,attempt_range=[100,200],
                  main_models=NAMES,control='HistGradientBoosting all modalities',selection='validation_logloss_only',
                  target='next_attempt_binary_success',scenario='existing perceptual simulator A; fixed random schedule',
                  simulator_observation_extension='noisy score and lagged latent motor sensor',
                  hidden_inputs_forbidden=['oracle','family','beginner','latent_sigma','true_ability'],
                  time_aware='time covariates, no explicit hidden decay',
                  cpu_smoke_only=args.smoke_only,versions=dict(python=platform.python_version(),torch=torch.__version__,
                  numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__),device=str(device),
                  gpu=torch.cuda.get_device_name(0) if device.type=='cuda' else None)
    write(out/'protocol_before_evaluation.json',protocol)
    timing,smoke_seconds=smoke(out,device)
    if args.smoke_only:
        write(out/'status.json',dict(status='smoke_passed',seconds=time.monotonic()-start));return
    if args.quick:
        n,low,high,seeds,epochs=80,100,120,[42],2
    else:
        n,low,high,seeds,epochs=1000,100,200,[42,83],18
        # Conservative extrapolation from all-model smoke measured on this GPU.
        projected=max(timing.values())*math.ceil(700/64)*(200/30)*2
        available=max(60,args.minutes*60-smoke_seconds-600)
        if projected*18*6>available:seeds=[42]
        epochs=max(2,min(18,int(available/max(projected*3*len(seeds),1))))
        if epochs<5:
            n=600;epochs=max(2,min(12,int(available/max(projected*.6*3*len(seeds),1))))
    protocol.update(actual_n=n,actual_attempt_range=[low,high],actual_seeds=seeds,epochs_max=epochs,
                    budget_minutes=args.minutes,smoke_seconds=smoke_seconds,timing_projection=timing)
    write(out/'plan_before_evaluation.json',protocol)
    print('PLAN',json.dumps(protocol),flush=True)
    data,_=generate(n,low,high,20261209,3,24 if args.quick else 48)
    splits=split(data);write(out/'splits.json',splits)
    vocab=fit_vocab(data,splits['train']);encoded={i:encode(r,vocab) for i,r in data.items()}
    norm=fit_normalizer(encoded,splits['train'])
    write(out/'vocabulary.json',dict(items=vocab,skills=SKILLS,score=SCORE_NAMES,coordination=COORD_NAMES,time=TIME_NAMES))
    write(out/'normalizer.json',norm);write(out/'causality.json',check_causality(data,vocab))
    # Save observable data separately from oracle audit columns. Neither hidden state nor oracle is tensorized.
    observable=[];truth=[]
    for i,rows in data.items():
        for r in rows:
            obs={k:v for k,v in r.items() if k not in ('oracle','beginner','score','coord')}
            obs.update({f'score_{k}':v for k,v in zip(SCORE_NAMES,r['score'])})
            obs.update({f'coord_{k}':v for k,v in zip(COORD_NAMES,r['coord'])});observable.append(obs)
            if r['oracle'] is not None:truth.append(dict(learner=i,t=r['t'],oracle=r['oracle'],beginner=r['beginner']))
    pd.DataFrame(observable).to_csv(out/'observations.csv.gz',index=False)
    pd.DataFrame(truth).to_csv(out/'oracle_audit.csv',index=False)
    del observable
    ts={s:tensorize(encoded,splits[s],norm,device) for s in ('train','validation','test')}
    # Allocation reserves time for every neural model and for evaluation; test remains unread for selection.
    training_end=start+max(30,args.minutes*60-480)
    paths=[];training_times={};histories={}
    for si,seed in enumerate(seeds):
        for mi,name in enumerate(NAMES[1:]):
            left=(len(seeds)-si)*3-mi
            slot=max(2,(training_end-time.monotonic())/max(left,1))
            model,seconds=train(name,seed,ts['train'],ts['validation'],len(vocab)+1,out,epochs,time.monotonic()+slot,device)
            paths.append((name,seed));training_times[(name,seed)]=seconds
            del model
    # ML fixed small control. Validation selects a boosting iteration, no test/inner random learner mixing.
    ml_start=time.monotonic()
    Xtr=flat_features(data,splits['train'],encoded,norm,vocab);ytr=np.concatenate([encoded[i]['y'] for i in splits['train']])
    Xva=flat_features(data,splits['validation'],encoded,norm,vocab);yva=np.concatenate([encoded[i]['y'] for i in splits['validation']])
    ml=HistGradientBoostingClassifier(max_iter=1,max_leaf_nodes=15,max_depth=5,learning_rate=.08,
                                     min_samples_leaf=40,l2_regularization=1.,early_stopping=False,warm_start=True,random_state=42)
    best=float('inf');best_ml=None;stale=0;mlcurve=[]
    for iterations in ([10,20] if args.quick else [20,40,60,80,100]):
        ml.set_params(max_iter=iterations);ml.fit(Xtr,ytr)
        val=log_loss(yva,ml.predict_proba(Xva)[:,1],labels=[0,1]);mlcurve.append(dict(iterations=iterations,val=float(val)))
        if val<best:best=val;best_ml=copy.deepcopy(ml);stale=0
        else:stale+=1
        if stale>=2 or time.monotonic()>start+args.minutes*60-300:break
    ml=best_ml;ml_time=time.monotonic()-ml_start
    import joblib
    joblib.dump(ml,out/'ML_all.joblib');write(out/'ML_config.json',dict(validation_curve=mlcurve,selected_iterations=ml.max_iter,train_seconds=ml_time,information='all modalities and causal summaries'))
    # Selection is finished for ALL models before evaluating the held-out test.
    meta=metadata(data,splits['test']);y=meta.y.to_numpy();sync(device)
    t=time.monotonic();ep=elo_predictions(data,splits['test']);elo_time=time.monotonic()-t
    Xt=flat_features(data,splits['test'],encoded,norm,vocab)
    t=time.monotonic();mp=ml.predict_proba(Xt)[:,1];ml_infer=time.monotonic()-t
    results=[];frames=[];cfs=[]
    # Probe learners independently drawn with a fixed seed; never chosen for favourable sensitivity.
    _,probes=generate(8 if args.quick else 24,30,40,123455,0,8,True)
    for seed in seeds:
        frame=meta.copy();frame['seed']=seed;frame['Elo']=ep;frame['ML_all']=mp;models={}
        for name in NAMES[1:]:
            model=new_model(name,len(vocab)+1).to(device)
            model.load_state_dict(torch.load(out/f'{name}_{seed}'/'best.pt',map_location=device,weights_only=True))
            sync(device);t=time.monotonic();frame[name]=predict(model,ts['test']);sync(device);elapsed=time.monotonic()-t
            models[name]=model
            results.append(dict(model=name,seed=seed,**metrics(y,frame[name].to_numpy()),train_seconds=training_times[(name,seed)],
                                inference_seconds=elapsed,inference_ms_per_attempt=elapsed*1000/len(y)))
        for name,p,train_sec,infer_sec in [('Elo',ep,0.,elo_time),('ML_all',mp,ml_time,ml_infer)]:
            results.append(dict(model=name,seed=seed,**metrics(y,p),train_seconds=train_sec,
                                inference_seconds=infer_sec,inference_ms_per_attempt=infer_sec*1000/len(y)))
        # Predictive core timings exclude encoding; hardware and batching recorded in plan.
        frame.to_csv(out/f'predictions_seed_{seed}.csv.gz',index=False);frames.append(frame)
        cfs+=counterfactuals(probes,models,ml,vocab,norm,device,seed)
        pd.DataFrame(results).to_csv(out/'summary.csv',index=False)
        write(out/'metrics.json',results)
        del models
    pred=pd.concat(frames,ignore_index=True);summary=pd.DataFrame(results)
    slices=[]
    for seed,df in pred.groupby('seed'):
        conditions=dict(beginner=df.beginner,short=df.t<10,medium=(df.t>=10)&(df.t<75),long=df.t>=75,
                        inactive=df.gap>=7,missing=df.missing,complete=~df.missing)
        for label,mask in conditions.items():
            if mask.sum()==0:continue
            sub=df[mask]
            for name in ALL:slices.append(dict(seed=int(seed),slice=label,model=name,**metrics(sub.y.to_numpy(),sub[name].to_numpy())))
    slices=pd.DataFrame(slices);slices.to_csv(out/'subgroups.csv',index=False)
    cf=pd.DataFrame(cfs);cf.to_csv(out/'counterfactuals.csv',index=False)
    amplitudes=[]
    for (seed,probe),df in cf[cf.factor=='answers'].groupby(['seed','probe']):
        for count in (5,10):
            correct=df[df.condition==f'{count}_correct'].iloc[0]
            wrong=df[df.condition==f'{count}_wrong'].iloc[0]
            for name in ALL:
                amplitudes.append(dict(seed=int(seed),probe=int(probe),last_n=count,model=name,
                                       delta_percentage_points=100*float(correct[name]-wrong[name]),
                                       oracle_delta_percentage_points=100*float(correct.oracle-wrong.oracle)))
    amplitude_table=pd.DataFrame(amplitudes)
    amplitude_table.to_csv(out/'recent_answer_sensitivity.csv',index=False)
    amplitude_table.groupby(['model','last_n']).delta_percentage_points.agg(['mean','std','min','max']).to_csv(out/'recent_answer_sensitivity_summary.csv')
    sens=[]
    for factor,df in cf.groupby('factor'):
        for name in ALL:
            sens.append(dict(factor=factor,model=name,oracle_rmse=float(np.sqrt(np.mean((df[name]-df.oracle)**2))),
                             interpretation='measurement intervention, not conditional ground truth' if factor!='gap' else 'hidden forgetting intervention'))
    pd.DataFrame(sens).to_csv(out/'counterfactual_oracle_errors.csv',index=False)
    paired=bootstrap(pred,out)
    oracle_rows=pred[pred.oracle.notna()]
    pd.DataFrame([dict(model=name,oracle_rmse=float(np.sqrt(np.mean((oracle_rows[name]-oracle_rows.oracle)**2))),
                       monte_carlo_samples=24 if args.quick else 48) for name in ALL]).to_csv(out/'natural_oracle_errors.csv',index=False)
    means=summary.groupby('model').logloss.mean();winner=means[NAMES].idxmin();bestall=means.idxmin()
    summary.groupby('model').agg({k:['mean','std'] for k in ['logloss','brier','auc','accuracy','balanced_accuracy','f1','ece','train_seconds','inference_seconds']}).to_csv(out/'summary_aggregated.csv')
    text=['# Conclusion automatique — données synthétiques uniquement',
          f'Comparaison complète : {n} apprenants ; {len(y)} tentatives de test ; {len(seeds)} initialisation(s) sur un split fixe.',
          f'Meilleur des quatre modèles principaux : **{winner}** (Log-loss moyenne {means[winner]:.5f}). Contrôle ML inclus : meilleur global **{bestall}**.',
          'Les graines concernent les poids neuronaux : Elo et ML sont déterministes et ne constituent pas des répétitions indépendantes.']
    for other in ['Elo','EnhancedGRU','TimeAwareGRU','ML_all']:
        gain=float(means[other]-means.MultimodalGRU);row=paired[paired.comparator==other].iloc[0]
        text.append(f'Multimodal vs {other} : réduction de Log-loss {gain:+.5f} ({100*gain/means[other]:+.2f} %), IC bootstrap apprenants [{row.ci_low:+.5f}, {row.ci_high:+.5f}].')
    if winner=='MultimodalGRU':
        text.append('La fusion est favorable dans ce monde simulé. Son avantage doit être confronté au contrôle ML, aux sous-groupes et aux intervalles ; aucune preuve de généralisation humaine.')
    else:
        text.append('Le multimodal ne gagne pas cette comparaison. Cette expérience seule ne permet pas de trancher entre redondance, bruit, modalités manquantes, signal moteur faible pour certaines compétences ou budget d’optimisation. Aucun scénario n’a été relancé pour changer ce résultat.')
    text += ['Enhanced→Time→Multi mélange ajout de caractéristiques et extension paramétrique ; ML_all aide à évaluer le bénéfice architectural sans l’isoler parfaitement.',
             'Les contrefactuels de réponses/coordination modifient les observations à état caché constant : une grande amplitude n’est pas une amélioration prouvée. L’inactivité agit sur l’oubli ; consulter ses erreurs oracle et la calibration naturelle.',
             'Un seul simulateur A, un seul split, oracle Monte-Carlo bruité, absence d’apprenants réels. Validation synthétique uniquement. Aucune intégration automatique.',
             f'Durée totale mesurée du script : {(time.monotonic()-start)/60:.2f} minutes. Inférence : noyau de prédiction en batch, hors encodage et chargement.']
    (out/'conclusion.md').write_text('\n\n'.join(text),encoding='utf-8')
    plots(pred,summary,out,slices,cf)
    write(out/'status.json',dict(status='complete',seconds=time.monotonic()-start,main_models=NAMES,ml_control=True,
                                  seeds=seeds,n=n,test_attempts=len(y),winner=winner,synthetic=True))
    print(summary.to_string(index=False),flush=True);print('\n'.join(text),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='results');ap.add_argument('--minutes',type=float,default=80)
    ap.add_argument('--cpu',action='store_true');ap.add_argument('--smoke-only',action='store_true');ap.add_argument('--quick',action='store_true')
    main(ap.parse_args())
