"""Predeclared secondary tasks and frozen-model observational stress tests."""
from __future__ import annotations
import argparse,copy,json
from pathlib import Path
import joblib
import numpy as np
import torch
from scipy.special import expit
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.metrics import log_loss,brier_score_loss,roc_auc_score,accuracy_score,f1_score,precision_score,recall_score
from .experiment import population,write_json,regression_metrics,freeze,REGIMES
from .features import windows,labels,Normalizer,tabular
from .models import fit_gru,predict,MusicalGRU

def restored(path):
    data=torch.load(path,map_location='cpu',weights_only=False);cfg=data['architecture']
    model=MusicalGRU(**cfg);model.load_state_dict(data['state_dict'])
    norm=Normalizer();s=data['normalizer'];norm.xscale=np.array(s['xscale'],np.float32);norm.cscale=np.array(s['cscale'],np.float32);norm.known_items=np.array(s['known_items'])
    return model,norm

def classification_metrics(y,p):
    p=np.clip(p,1e-6,1-1e-6);hard=p>=.5
    bins=[];ece=0.
    for lo in np.arange(0,1,.1):
        mask=(p>=lo)&(p<lo+.1)
        if mask.any():
            acc=float(y[mask].mean());conf=float(p[mask].mean());n=int(mask.sum());ece+=n/len(y)*abs(acc-conf)
            bins.append({'low':float(lo),'n':n,'success_rate':acc,'mean_probability':conf})
    return {'log_loss':float(log_loss(y,p,labels=[0,1])),'brier':float(brier_score_loss(y,p)),
            'roc_auc':float(roc_auc_score(y,p)) if len(np.unique(y))==2 else None,
            'accuracy':float(accuracy_score(y,hard)),'f1':float(f1_score(y,hard,zero_division=0)),
            'ece_10_equal_width':ece,'reliability':bins,'coverage':1.,'n':len(y)}

def secondary(root):
    root=Path(root)
    for regime in REGIMES:
        out=root/'secondary'/regime;out.mkdir(parents=True,exist_ok=True)
        if (out/'complete.json').exists():continue
        tr=population(root,regime,'train',10000 if regime=='C' else 500);va=population(root,regime,'validation',100);te=population(root,regime,'test',200)
        raw=[windows(p[0],'HSCT',20,(9,19,39,59,79,99) if i==0 else (59,),max_learners=500 if i==0 else None) for i,p in enumerate((tr,va,te))]
        norm=Normalizer().fit(raw[0]);tw,vw,ew=map(norm.transform,raw)
        y,vy,ey=[labels(p[1],w,'success').astype(float) for p,w in zip((tr,va,te),(tw,vw,ew))]
        xt,xv,xe=map(tabular,(tw,vw,ew));pred={'truth':ey,'learner':te[0]['learner_ids'][ew.learners]}
        pred['constant']=np.full(len(ey),y.mean())
        # Train-only regularized logistic control, same full input window.
        clf=LogisticRegression(C=.1,max_iter=500,solver='liblinear').fit(xt,y);pred['logistic']=clf.predict_proba(xe)[:,1];joblib.dump(clf,out/'logistic.joblib',compress=3)
        training={}
        for seed in (42,43,44):
            model,info=fit_gru(tw,y,vw,vy,seed=seed,task='success');name=f'gru_success_s{seed}';pred[name]=expit(predict(model,ew));training[name]=info
            torch.save({'state_dict':model.state_dict(),'architecture':{k:info[k] for k in ('features','context','hidden','variant','task')},'normalizer':norm.state(),'synthetic':True},out/(name+'.pt'))
        np.savez_compressed(out/'classification-predictions.npz',**pred)
        metrics={k:classification_metrics(ey,p) for k,p in pred.items() if k not in ('truth','learner')}
        # Auxiliary probe ONLY: latent labels train this diagnostic readout, never encoder/input.
        sy=labels(tr[1],tw,'skills');sey=labels(te[1],ew,'skills')
        skillpred={'truth':sey,'constant':np.tile(sy.mean(0),(len(sey),1))}
        sr=Ridge(alpha=10,solver='lsqr').fit(xt,sy);skillpred['window_ridge']=sr.predict(xe);joblib.dump(sr,out/'skills-window-ridge.joblib',compress=3)
        for seed in (42,43,44):
            model,trainednorm=restored(root/'runs'/'core'/regime/'HSCT'/'n500-l20'/f'gru_enhanced_s{seed}.pt')
            # Identical train-only normalization to core run; frozen encoder.
            ztr=predict(model,trainednorm.transform(raw[0]),representation=True);zte=predict(model,trainednorm.transform(raw[2]),representation=True)
            probe=Ridge(alpha=1).fit(ztr,sy);skillpred[f'gru_probe_s{seed}']=probe.predict(zte);joblib.dump(probe,out/f'skills-probe-s{seed}.joblib',compress=3)
        skillmetrics={}
        for name,p in skillpred.items():
            if name=='truth':continue
            corr=[float(np.corrcoef(sey[:,i],p[:,i])[0,1]) if np.std(p[:,i])>1e-7 else None for i in range(3)]
            weak=sey<.45;pw=p<.45
            skillmetrics[name]={'mae_per_skill':np.abs(p-sey).mean(0).tolist(),'correlation_per_skill':corr,
                'weakness_precision':float(precision_score(weak.ravel(),pw.ravel(),zero_division=0)),
                'weakness_recall':float(recall_score(weak.ravel(),pw.ravel(),zero_division=0)),
                'weakness_f1':float(f1_score(weak.ravel(),pw.ravel(),zero_division=0)),
                'weakest_skill_top1':float(np.mean(np.argmin(p,1)==np.argmin(sey,1)))}
        np.savez_compressed(out/'skill-predictions.npz',**skillpred)
        write_json(out/'training.json',training)
        write_json(out/'complete.json',{'provenance':'SYNTHETIC','classification':metrics,'skills':skillmetrics,
            'limitation':'Latent-skill probes use synthetic train truth as auxiliary supervision. They do not validate human skills or train the prediction encoder.'})
        print('Secondary completed '+regime,flush=True)

def stress(root):
    root=Path(root);out=root/'robustness';out.mkdir(parents=True,exist_ok=True)
    test=population(root,'C','test',200);a,t=test[:2]
    base=root/'runs'/'core'/'C'/'HSCT'/'n500-l20'
    allresults={}
    scenarios={'clean':{},'score_absent':{'s':1.},'coord_absent':{'c':1.},'both_absent':{'s':1.,'c':1.},
               'random_missing_30':{'s':.3,'c':.3},'random_missing_60':{'s':.6,'c':.6},
               'capture_dependent_missing':{'mnar':True},'coord_noise_25ms':{'noise':25.},
               'score_feature_noise':{'score_noise':.25},'contradictory_timing_sign':{'flip':True}}
    for name,cfg in scenarios.items():
        observed=copy.deepcopy(a);rng=np.random.default_rng(9103)
        if 's' in cfg:observed['score_mask']&=rng.random(a['score_mask'].shape)>=cfg['s']
        if 'c' in cfg:observed['coord_mask']&=rng.random(a['coord_mask'].shape)>=cfg['c']
        if cfg.get('mnar'):observed['coord_mask']&=rng.random(a['coord_mask'].shape)<observed['quality']
        if 'noise' in cfg:
            observed['coord'][:,:,:5]+=rng.normal(0,cfg['noise'],observed['coord'][:,:,:5].shape)
            observed['coord'][:,:,1:5]=np.maximum(0,observed['coord'][:,:,1:5])
        if 'score_noise' in cfg:observed['score']=np.maximum(0,observed['score']+rng.normal(0,cfg['score_noise'],observed['score'].shape)).astype(np.float32)
        if cfg.get('flip'):observed['coord'][:,:,0]*=-1
        w=windows(observed,'HSCT',20,(59,));y=labels(t,w);p={'truth':y,'learner':a['learner_ids'][w.learners]}
        for seed in (42,43,44):
            model,norm=restored(base/f'gru_enhanced_s{seed}.pt');p[f'gru_s{seed}']=predict(model,norm.transform(w))
        for modelname in ('ridge','forest','histgb'):
            model=joblib.load(base/(modelname+'.joblib'));p[modelname]=np.clip(model.predict(tabular(norm.transform(w))),0,1)
        p['last']=w.last
        allresults[name]={k:regression_metrics(y,v,w.learners) for k,v in p.items() if k not in ('truth','learner')}
        np.savez_compressed(out/(name+'.npz'),**p)
    write_json(out/'complete.json',{'scenarios':allresults,'interpretation':'Observation-only feature stress on frozen C models. Targets identical; aggregate feature noise is not a real OMR/GraphNet run.'})
    print('Robustness completed',flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',default='artifacts/synthetic/v1');p.add_argument('--stage',choices=['secondary','stress'],required=True);args=p.parse_args()
    torch.set_num_threads(2);freeze(args.root)
    (secondary if args.stage=='secondary' else stress)(args.root)
if __name__=='__main__':main()
