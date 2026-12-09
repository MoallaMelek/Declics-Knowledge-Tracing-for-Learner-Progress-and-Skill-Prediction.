"""Predeclared exploratory LOPO study. No feature or hyperparameter is selected on test results."""
from __future__ import annotations
from pathlib import Path
import copy, csv, hashlib, json, random, time
import numpy as np
import torch
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from .contracts import digest
from .longitudinal import causal_sample, TrainNormalizer, ml_vector
from .models import MultimodalGRU, batch

PLAN={'target':'median_finite_PD','primary':'T4 given T1-T3','secondary':'all 66 next-trial transitions',
      'split':'leave one participant out; next two remaining sorted participants for validation; other eight train',
      'conditions':['H','HS'],'blocked_conditions':['HC','HSC'],
      'seeds':[42,43,44],'primary_seed':42,'hidden':12,'epochs':150,'patience':25,
      'lr':.01,'weight_decay':.03,'loss':'MSE on observed finite PD; Softplus output',
      'selection':'lowest validation T4 MAE; no refit on validation; same train people for ML and DL',
      'ridge_alpha':1.,'tree_max_iter':100,'tree_max_leaf_nodes':3,'tree_min_samples_leaf':5,
      'tree_l2':1.,'tree_learning_rate':.05,
      'S_scope':'initial meter/key, violin part rank and PDF page count; verified PDF metadata, not full OMR',
      'common_context':'query trial number, condition and fragment identity for every ML and DL model',
      'missing_labels':'finite-only medians, no imputed target; report coverage',
      'calendar_time':'unavailable; no invented inter-session intervals',
      'uncertainty':'paired errors grouped by eleven people; bootstrap exploratory only',
      'claim':'no general DL superiority, no pedagogical causality, no automatic OMR benefit from four references'}


def examples(data,info):
    return [causal_sample(s,t,data['references'],info,with_label=True) for s in data['sequences'] for t in (1,2,3)]


def train_gru(train,val,info,seed,normalizer):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    tr=[normalizer.transform(s) for s in train];va=[normalizer.transform(s) for s in val if s['cutoff']==3]
    model=MultimodalGRU(tr[0]['history'].shape[1],len(tr[0]['context']),hidden=PLAN['hidden'])
    optimizer=torch.optim.AdamW(model.parameters(),lr=PLAN['lr'],weight_decay=PLAN['weight_decay'])
    X=batch(tr);V=batch(va);y=torch.tensor([s['target'] for s in tr]);yv=torch.tensor([s['target'] for s in va])
    best=float('inf');best_state=None;best_epoch=0;curves=[];waiting=0
    for epoch in range(PLAN['epochs']):
        model.train();optimizer.zero_grad();prediction=model(*X);loss=((prediction-y)**2).mean()
        loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step()
        model.eval()
        with torch.inference_mode():mae=float(torch.abs(model(*V)-yv).mean())
        curves.append({'epoch':epoch+1,'train_MSE':float(loss.detach()),'validation_T4_MAE':mae})
        if mae < best-1e-7:
            best=mae;best_state=copy.deepcopy(model.state_dict());best_epoch=epoch+1;waiting=0
        else:waiting+=1
        if waiting>=PLAN['patience']:break
    model.load_state_dict(best_state);model.eval()
    return model,best_epoch,best,curves


def table(rows,primary):
    result=[]
    for name in sorted({r['model'] for r in rows}):
        sub=[r for r in rows if r['model']==name and (not primary or r['future_trial']==4)]
        errors=np.array([r['prediction']-r['observed_PD'] for r in sub]);per=[]
        for learner in sorted({r['learner'] for r in sub}):
            a=np.array([r['prediction']-r['observed_PD'] for r in sub if r['learner']==learner])
            per.append({'learner':learner,'n':len(a),'MAE':float(abs(a).mean()),'RMSE':float(np.sqrt((a*a).mean()))})
        result.append({'model':name,'n_predictions':len(sub),'n_people':len(per),
                       'MAE':float(np.mean([r['MAE'] for r in per])), 'RMSE':float(np.sqrt((errors*errors).mean())),
                       'participant_MAE_SD':float(np.std([r['MAE'] for r in per],ddof=1)), 'per_participant':per})
    return result


def run(dataset,output,conditions=('H','HS')):
    dataset,output=Path(dataset),Path(output)
    if output.exists() and any(output.iterdir()):raise ValueError('Use a fresh experiment directory; never overwrite a result')
    output.mkdir(parents=True,exist_ok=True)
    if not conditions or any(c not in ('H','HS','HC','HSC') for c in conditions):raise ValueError('Invalid information conditions')
    data=json.loads(dataset.read_text(encoding='utf-8'));sha=hashlib.sha256(dataset.read_bytes()).hexdigest()
    # Fail before training if an advertised modality is absent or synthetic.
    for info in conditions:examples(data,info)
    people=sorted({s['learner'] for s in data['sequences']});assert len(people)==11 and len(data['sequences'])==22
    plan=copy.deepcopy(PLAN);plan['dataset_sha256']=sha;plan['conditions']=list(conditions)
    plan['implementation_sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py') if p.name in ('experiment.py','longitudinal.py','models.py')}
    plan_hash=digest(plan);(output/'protocol.json').write_text(json.dumps(plan,indent=2));(output/'protocol.sha256').write_text(plan_hash)
    # Protocol is committed to disk BEFORE training or evaluating any model.
    pred=[];folds=[];curves=[];started=time.monotonic();torch.set_num_threads(2)
    with threadpool_limits(limits=2):
        for fold,test in enumerate(people):
            remaining=[p for p in people if p!=test];val=remaining[:2];train=remaining[2:]
            assert not set(train)&set(val) and test not in train+val
            folds.append({'heldout':test,'train':train,'validation':val})
            for info in conditions:
                all_samples=examples(data,info);tr=[s for s in all_samples if s['learner'] in train]
                va=[s for s in all_samples if s['learner'] in val];te=[s for s in all_samples if s['learner']==test]
                n=TrainNormalizer().fit(tr)
                x=np.stack([ml_vector(n.transform(s)) for s in tr]);xt=np.stack([ml_vector(n.transform(s)) for s in te]);y=np.array([s['target'] for s in tr])
                baselines={'ridge':Ridge(alpha=PLAN['ridge_alpha']),
                    'trees':HistGradientBoostingRegressor(max_iter=PLAN['tree_max_iter'],max_leaf_nodes=PLAN['tree_max_leaf_nodes'],
                        min_samples_leaf=PLAN['tree_min_samples_leaf'],l2_regularization=PLAN['tree_l2'],
                        learning_rate=PLAN['tree_learning_rate'],random_state=42,early_stopping=False)}
                def record(name,values):
                    for s,v in zip(te,values):pred.append({'model':name,'learner':test,'sample':s['id'],
                        'future_trial':s['cutoff']+1,'prediction':float(max(0,v)),'observed_PD':s['target'],
                        'protocol_sha256':plan_hash,'dataset_sha256':sha})
                if info=='H':
                    record('constant-train',np.full(len(te),y.mean()))
                    record('last-observed',[float(s['history'][-1,0]) for s in te])
                for name,model in baselines.items():
                    model.fit(x,y);record(f'{name}-{info}',model.predict(xt))
                for seed in PLAN['seeds']:
                    model,ep,vm,curve=train_gru(tr,va,info,seed,n)
                    with torch.inference_mode():p=model(*batch([n.transform(s) for s in te])).numpy()
                    record(f'GRU-{info}-s{seed}',p)
                    path=output/'checkpoints'/f'{test}-{info}-s{seed}.pt';path.parent.mkdir(exist_ok=True)
                    torch.save({'state':model.state_dict(),'history_dim':model.history_dim,'context_dim':model.context_dim,
                        'hidden':model.hidden,'use_time':False,'task':'PD','target':'median_finite_PD','information':info,
                        'normalizer':n.state(),'heldout_learner':test,'train_learners':train,'validation_learners':val,
                        'seed':seed,'best_epoch':ep,'validation_T4_MAE':vm,'protocol_sha256':plan_hash,'dataset_sha256':sha},path)
                    curves.append({'fold':test,'information':info,'seed':seed,'best_epoch':ep,'curve':curve})
                print(f'fold {fold+1}/11 {test} {info} finished',flush=True)
            (output/'progress.json').write_text(json.dumps({'folds':folds,'elapsed_seconds':time.monotonic()-started},indent=2))
    with (output/'predictions.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(pred[0]));w.writeheader();w.writerows(pred)
    primary=table(pred,True);secondary=table(pred,False)
    lookup={r['model']:r for r in primary};comparisons=[];rng=np.random.default_rng(20261207)
    for a,b in [('GRU-H-s42','trees-H'),('GRU-HS-s42','GRU-H-s42'),('GRU-HS-s42','trees-HS'),('ridge-HS','ridge-H')]:
        if a not in lookup or b not in lookup:continue
        e=np.array([r['MAE'] for r in lookup[a]['per_participant']])-np.array([r['MAE'] for r in lookup[b]['per_participant']])
        boots=e[rng.integers(0,len(e),size=(10000,len(e)))].mean(1)
        comparisons.append({'a':a,'b':b,'MAE_difference_a_minus_b':float(e.mean()),
            'exploratory_grouped_bootstrap_95_percentile':np.quantile(boots,[.025,.975]).tolist(),
            'n_independent_people':11,'interpretation':'Negative favors a; exploratory uncertainty, not proof of general superiority'})
    summary={'status':'complete','provenance':'real_exploratory','protocol_sha256':plan_hash,'dataset_sha256':sha,
        'primary':primary,'secondary':secondary,'paired_comparisons':comparisons,'folds':folds,
        'checkpoints_trained':len(people)*len(conditions)*len(PLAN['seeds']),'elapsed_seconds':time.monotonic()-started,
        'matrix':{c:('executed'+(': initial PDF notation metadata only' if c=='HS' else '')) if c in conditions else
                    ('blocked: real coordination and aligned reference unavailable' if 'C' in c else 'not run') for c in ('H','HS','HC','HSC')},
        'limits':data['limitations']+['Static S on four fragments is redundant with fragment identity in H; no independent OMR benefit demonstrated',
                                    'Three optimization seeds are not three population replications']}
    (output/'summary.json').write_text(json.dumps(summary,indent=2));(output/'training-curves.json').write_text(json.dumps(curves))
    return summary
