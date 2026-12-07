"""Frozen, resumable synthetic experiments, with complete per-learner predictions."""
from __future__ import annotations
import argparse,hashlib,json,os,platform,time
from pathlib import Path
from dataclasses import asdict
import joblib
import numpy as np
import torch
from sklearn.ensemble import RandomForestRegressor,HistGradientBoostingRegressor
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.metrics import mean_absolute_error,mean_squared_error,log_loss,brier_score_loss,roc_auc_score,accuracy_score,f1_score
from scipy.special import expit
from .generator import Config,generate,load_population,REGIMES
from .features import windows,labels,Normalizer,tabular,CONDITIONS
from .models import fit_gru,predict
from . import VERSION

def write_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp');temporary.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8');temporary.replace(path)

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def resources():
    import ctypes
    class Memory(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ['total','available','page_total','page_available','virtual_total','virtual_available','extended']]
    result={'cpu_count':os.cpu_count(),'processor':platform.processor(),'python':platform.python_version(),'torch':torch.__version__,'torch_threads':torch.get_num_threads(),'cuda':torch.cuda.is_available()}
    if os.name=='nt':
        m=Memory();m.length=ctypes.sizeof(m);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m));result.update(ram_total_bytes=m.total,ram_available_bytes=m.available)
    return result

def audit(a,t,catalog):
    valid=np.arange(a['result'].shape[1])[None]<a['lengths'][:,None]
    y=t['true_fraction'];ys=y[valid]
    repeat=a['exercise'][:,1:]==a['exercise'][:,:-1];delta=y[:,1:]-y[:,:-1];v=valid[:,1:]
    def avg(x):return float(np.mean(x)) if len(x) else None
    return {'synthetic':True,'n_learners':len(y),'n_attempts':int(valid.sum()),'length_min':int(a['lengths'].min()),'length_max':int(a['lengths'].max()),
            'target_quantiles':np.quantile(ys,[0,.1,.25,.5,.75,.9,1]).tolist(),'binary_success_fraction':avg(t['trial_success'][valid]),
            'between_learner_variance':float(np.var([np.mean(y[i,:L]) for i,L in enumerate(a['lengths'])])),
            'mean_within_learner_variance':float(np.mean([np.var(y[i,:L]) for i,L in enumerate(a['lengths'])])),
            'adjacent_correlation':float(np.corrcoef(y[:,:-1][v],y[:,1:][v])[0,1]),
            'mean_change_repetition':avg(delta[repeat&v]),'mean_change_switch':avg(delta[~repeat&v]),
            'mean_change_after_gap_gt7':avg(delta[(a['gap_days'][:,1:]>7)&v]),
            'mean_change_after_gap_le7':avg(delta[(a['gap_days'][:,1:]<=7)&v]),
            'missing_score_fraction':1-avg(a['score_mask'][valid]),'missing_coord_fraction':1-avg(a['coord_mask'][valid]),
            'gap_days_quantiles':np.quantile(a['gap_days'][valid],[0,.5,.9,.99,1]).tolist(),
            'skill_initial_means':t['initial_skills'].mean(0).tolist(),'skill_final_means':t['skills'][np.arange(len(y)),a['lengths']-1].mean(0).tolist(),
            'mean_true_omissions':avg(t['omitted_count'][valid]),'mean_true_pitch_errors':avg(t['pitch_error_count'][valid]),
            'observed_signed_bias_quantiles':np.quantile(a['coord'][:,:,0][valid&a['coord_mask']],[0,.25,.5,.75,1]).tolist(),
            'exercise_counts':np.bincount(a['exercise'][valid],minlength=len(catalog)).tolist(),
            'feature_target_correlations':{str(i):float(np.corrcoef(a['score'][:,:,i][valid],ys)[0,1]) for i in range(9)},
            'causal_warning':'Associations in audit are descriptive, not human causal estimates; no human calibration.'}

def population(root,regime,split,n,T=100):
    p=Path(root)/'datasets'/regime/split
    seed=101+1000*list(REGIMES).index(regime)
    if not (p/'metadata.json').exists():
        data=generate(Config(regime=regime,n_learners=n,max_attempts=T,seed=seed,population=split),p)
        write_json(p/'audit.json',audit(data[0],data[1],data[3]))
    a,t,m,c=load_population(p,include_truth=True)
    if m['config']['n_learners']!=n or m['config']['max_attempts']!=T:raise ValueError('Population configuration mismatch')
    return a,t,m,c

def regression_metrics(y,p,learners):
    e=np.abs(y-p);unique=np.unique(learners);per=np.array([e[learners==i].mean() for i in unique])
    rng=np.random.default_rng(1907);boot=per[rng.integers(0,len(per),(1000,len(per)))].mean(1)
    return {'mae':float(e.mean()),'rmse':float(np.sqrt(np.mean((y-p)**2))),
            'learner_bootstrap_mae_ci95':np.quantile(boot,[.025,.975]).tolist(),'n_queries':len(y),'n_learners':len(unique)}

def simple_predictions(w,normalizer):
    # Recover teacher fractions from scale for the historical summary baselines.
    values=w.x[:,:,0]*normalizer.xscale[0];valid=np.arange(values.shape[1])[None]<w.lengths[:,None]
    ema=[]
    for row,L in zip(values,w.lengths):
        s=row[0]
        for value in row[1:L]:s=.7*s+.3*value
        ema.append(s)
    return {'last':w.last,'history_mean':(values*valid).sum(1)/w.lengths,'ema':np.array(ema)}

def model_factories(seed=42):
    return {'ridge':lambda:Ridge(alpha=10,solver='lsqr'),
            'forest':lambda:RandomForestRegressor(n_estimators=48,max_depth=10,min_samples_leaf=5,max_features=.7,n_jobs=2,random_state=seed),
            'histgb':lambda:HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=15,l2_regularization=2,random_state=seed)}

def run_cell(root,regime,condition,trainpop,valpop,testpop,*,train_n=500,history=20,tag='core',seeds=(42,43,44),variants=('enhanced',),epochs=14,shuffle=False,mask_features=True,train_times=(9,19,39,59,79,99),test_times=(59,),ml=True):
    root=Path(root);out=root/'runs'/tag/regime/condition/f'n{train_n}-l{history}';out.mkdir(parents=True,exist_ok=True)
    config={'version':VERSION,'regime':regime,'condition':condition,'train_n':train_n,'history':history,'tag':tag,'seeds':list(seeds),'variants':list(variants),'epochs':epochs,'shuffle':shuffle,'mask_features':mask_features,'train_times':list(train_times),'test_times':list(test_times),'ml':ml}
    if (out/'complete.json').exists():
        saved=json.loads((out/'config.json').read_text())
        if saved!=config:raise ValueError('Refuse to reuse a run with a different config')
        return json.loads((out/'complete.json').read_text())
    write_json(out/'config.json',config)
    train=windows(trainpop[0],condition,history,train_times,max_learners=train_n,shuffle=shuffle,mask_features=mask_features)
    val=windows(valpop[0],condition,history,test_times,shuffle=shuffle,mask_features=mask_features)
    test=windows(testpop[0],condition,history,test_times,shuffle=shuffle,mask_features=mask_features)
    train_ids=set(trainpop[0]['learner_ids'][np.unique(train.learners)])
    if train_ids&set(testpop[0]['learner_ids']) or train_ids&set(valpop[0]['learner_ids']):raise ValueError('Learner leakage')
    normal=Normalizer().fit(train);train,val,test=map(normal.transform,(train,val,test))
    write_json(out/'normalizer.json',normal.state())
    y,vy,ty=[labels(p[1],w) for p,w in [(trainpop,train),(valpop,val),(testpop,test)]]
    predictions={'truth':ty,'learner':testpop[0]['learner_ids'][test.learners],'time':test.times,'exercise':testpop[0]['exercise'][test.learners,test.times]}
    results={};train_seconds={};histories={}
    for name,p in simple_predictions(test,normal).items():predictions[name]=p
    predictions['constant']=np.full(len(ty),y.mean())
    if ml:
        xt,xv,xe=map(tabular,(train,val,test))
        for name,factory in model_factories().items():
            started=time.perf_counter();model=factory();model.fit(xt,y);predictions[name]=np.clip(model.predict(xe),0,1)
            train_seconds[name]=time.perf_counter()-started;joblib.dump(model,out/(name+'.joblib'),compress=3)
        model=Ridge(alpha=10,solver='lsqr').fit(xt,y-train.last)
        predictions['ridge_residual']=np.clip(test.last+model.predict(xe),0,1);joblib.dump(model,out/'ridge-residual.joblib',compress=3)
    for variant in variants:
        for seed in seeds:
            name=f'gru_{variant}_s{seed}';model,info=fit_gru(train,y,val,vy,seed,variant,epochs=epochs)
            predictions[name]=predict(model,test);histories[name]=info;train_seconds[name]=info['seconds']
            torch.save({'state_dict':model.state_dict(),'architecture':{k:info[k] for k in ('features','context','hidden','variant','task')},'normalizer':normal.state(),'synthetic':True,'version':VERSION},out/(name+'.pt'))
    for name,p in predictions.items():
        if name not in ('truth','learner','time','exercise'):results[name]=regression_metrics(ty,p,test.learners)
    np.savez_compressed(out/'predictions.npz',**predictions)
    write_json(out/'training.json',histories)
    result={'config':config,'metrics':results,'training_seconds':train_seconds,'train_queries':len(y),'test_queries':len(ty),'provenance':'SYNTHETIC','complete':True}
    write_json(out/'complete.json',result)
    print(json.dumps({'run':str(out.relative_to(root)),'complete':True,'mae':{k:round(v['mae'],5) for k,v in results.items()}}),flush=True)
    return result

def pilot(root):
    root=Path(root)/'pilot';started=time.perf_counter()
    train=population(root,'C','train',80,40);val=population(root,'C','validation',24,40);test=population(root,'C','test',24,40)
    result=run_cell(root,'C','HSCT',train,val,test,train_n=80,history=10,seeds=(42,),variants=('enhanced','residual','time'),epochs=3,train_times=(9,19,29,39),test_times=(29,))
    result['wall_seconds']=time.perf_counter()-started;write_json(root/'pilot-summary.json',result)

def freeze(root):
    root=Path(root);p=root/'preregistration.json'
    protocol={'version':VERSION,'target':'next_true_correct_fraction','tolerance_ms':80,'success_threshold':.6,
        'regimes':REGIMES,'train_learners':500,'validation_learners':100,'test_learners':200,'attempts_max':100,
        'main_history':20,'train_query_indices':[9,19,39,59,79,99],'main_test_query_index':59,
        'conditions':list(CONDITIONS),'seeds':[42,43,44],'epochs_max':14,'patience':4,'hidden':24,
        'optimizer':'AdamW lr=.003 wd=.001; batch128; gradient norm2; MSE; validation checkpoint',
        'primary_metric':'MAE; learner-cluster bootstrap; all negative results retained',
        'selection':'All predefined architectures reported; no test-based selection; fixed ML hyperparameters',
        'learning_curve':{'regime':'C','nested_train_sizes':[100,500,1000,5000,10000],'test_cohort':'C/test common n200','seeds':[42,43,44]},
        'history_ablation':{'regime':'C','lengths':[1,4,10,20,50],'same_query_index':59,'condition':'HSCT','train_n':500},
        'order_ablation':'C HSCT shuffled same whole records including masks/items; train and test; same query/last baseline',
        'robustness':'Frozen C HSCT models under observation-only deletion/noise; truth unchanged; G naturally noisy; H unseen families plus shift',
        'secondary_tasks':'Separate success classifiers; latent-skill probes trained only on train truth as auxiliary labels, never feature inputs; weakness threshold .45',
        'budget_rule':'Pilot is excluded; prioritize all8x6 main cells. Record any resource-limited extension omissions, do not select by favourable test results.',
        'dependencies':{'torch':torch.__version__,'numpy':np.__version__},'resources':resources(),
        'code_sha256':{name:sha(Path(__file__).parent/name) for name in ('__init__.py','catalog.py','generator.py','features.py','models.py','experiment.py','extensions.py')}}
    if p.exists():
        old=json.loads(p.read_text());
        if old['code_sha256']!=protocol['code_sha256']:raise ValueError('Code differs from frozen protocol; create an amendment before further final tests')
        return old
    protocol['frozen_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    write_json(p,protocol);write_json(root/'preregistration-sha256.json',{'sha256':sha(p)})
    return protocol

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--root',default='artifacts/synthetic/v1');parser.add_argument('--stage',choices=['pilot','freeze','core','curves','history'],default='pilot');args=parser.parse_args()
    torch.set_num_threads(2);root=Path(args.root)
    if args.stage=='pilot':pilot(root);return
    protocol=freeze(root)
    if args.stage=='freeze':print(json.dumps(protocol['resources']));return
    if args.stage=='core':
        for regime in REGIMES:
            train=population(root,regime,'train',10000 if regime=='C' else 500)
            val=population(root,regime,'validation',100);test=population(root,regime,'test',200)
            for condition in CONDITIONS:
                variants=('enhanced','standard') if condition=='H' else (('enhanced','residual','time') if condition=='HSCT' else ('enhanced',))
                run_cell(root,regime,condition,train,val,test,variants=variants)
    else:
        train=population(root,'C','train',10000);val=population(root,'C','validation',100);test=population(root,'C','test',200)
        if args.stage=='curves':
            for n in [100,500,1000,5000,10000]:run_cell(root,'C','HSCT',train,val,test,train_n=n,tag='population',variants=('enhanced','residual'))
        elif args.stage=='history':
            for L in [1,4,10,20,50]:run_cell(root,'C','HSCT',train,val,test,history=L,tag='history')
            run_cell(root,'C','HSCT',train,val,test,tag='shuffled',shuffle=True)
            run_cell(root,'C','HSCT',train,val,test,tag='no-mask',mask_features=False)

if __name__=='__main__':main()
