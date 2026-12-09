"""Causal query windows. This module accepts observations ONLY, never latent truth."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

CONDITIONS=('H','HS','HC','HSC','HT','HSCT')

@dataclass
class Windows:
    x:np.ndarray
    items:np.ndarray
    context:np.ndarray
    query_item:np.ndarray
    lengths:np.ndarray
    last:np.ndarray
    learners:np.ndarray
    times:np.ndarray
    names:list

    def subset(self, indices):
        return Windows(**{k:(v[indices] if isinstance(v,np.ndarray) else v) for k,v in vars(self).items()})

def windows(observed,condition='H',history=20,query_times=(59,),*,max_learners=None,shuffle=False,mask_features=True):
    if condition not in CONDITIONS or history<1:raise ValueError('Invalid condition/window')
    a=observed;N=len(a['lengths']) if max_learners is None else min(max_learners,len(a['lengths']))
    cases=[(i,t) for i in range(N) for t in query_times if 0<t<int(a['lengths'][i])]
    if not cases:raise ValueError('No eligible query')
    people,times=np.array(cases,dtype=int).T
    lengths=np.minimum(times,history);pos=np.maximum(0,times-history)[:,None]+np.arange(history)
    valid=np.arange(history)[None]<lengths[:,None]
    pos=np.minimum(pos,a['result'].shape[1]-1)
    y=a['result'][people[:,None],pos];notes=a['n_evaluated'][people[:,None],pos]
    success=np.cumsum(np.where(valid,y*notes,0),axis=1)
    failure=np.cumsum(np.where(valid,(1-y)*notes,0),axis=1)
    columns=[y[...,None],np.log1p(success)[...,None],np.log1p(failure)[...,None]]
    names=['past_teacher_fraction','log_cumulative_correct_notes_in_window','log_cumulative_incorrect_notes_in_window']
    context=[np.log1p(lengths)[:,None]]
    if 'S' in condition:
        sm=a['score_mask'][people[:,None],pos]&valid
        columns.append(np.where(sm[...,None],a['score'][people[:,None],pos],0))
        names.extend(['score_'+str(i) for i in range(9)])
        qm=a['score_mask'][people,times]
        context.append(np.where(qm[:,None],a['score'][people,times],0))
        if mask_features:
            columns.append(sm[...,None]);names.append('score_available');context.append(qm[:,None])
    if 'C' in condition:
        cm=a['coord_mask'][people[:,None],pos]&valid
        columns.append(np.where(cm[...,None],a['coord'][people[:,None],pos],0))
        names.extend(['coord_'+str(i) for i in range(8)])
        if mask_features:columns.append(cm[...,None]);names.append('coord_available')
    if 'T' in condition:
        columns.append(np.log1p(a['gap_days'][people[:,None],pos])[...,None]);names.append('log_gap_days')
        context.append(np.log1p(a['gap_days'][people,times])[:,None])
    x=np.where(valid[...,None],np.concatenate(columns,axis=-1),0).astype(np.float32)
    items=np.where(valid,a['exercise'][people[:,None],pos]+1,0).astype(np.int64)
    if shuffle:
        rng=np.random.default_rng(8501)
        for i,L in enumerate(lengths):
            order=rng.permutation(L);x[i,:L]=x[i,order];items[i,:L]=items[i,order]
    return Windows(x,items,np.concatenate(context,axis=1).astype(np.float32),
                   a['exercise'][people,times].astype(np.int64)+1,lengths,
                   a['result'][people,times-1].copy(),people,times,names)

class Normalizer:
    """Train-only scale, never infer parameters from validation/test. Padding stays zero."""
    def fit(self,w):
        valid=np.arange(w.x.shape[1])[None]<w.lengths[:,None]
        self.xscale=np.maximum(np.sqrt(np.mean(w.x[valid]**2,axis=0)),1e-4)
        self.cscale=np.maximum(np.sqrt(np.mean(w.context**2,axis=0)),1e-4)
        self.known_items=np.unique(np.concatenate([w.items.ravel(),w.query_item]))
        return self
    def transform(self,w):
        items=np.where(np.isin(w.items,self.known_items),w.items,0)
        query=np.where(np.isin(w.query_item,self.known_items),w.query_item,0)
        return Windows(w.x/self.xscale,items,w.context/self.cscale,query,w.lengths,
                       w.last,w.learners,w.times,w.names)
    def state(self):return {'xscale':self.xscale.tolist(),'cscale':self.cscale.tolist(),'known_items':self.known_items.tolist(),'fit_unit':'training windows only'}

def tabular(w):
    """Same window incl ordered values, categorical identities, masks and current context.

    One-hot identities in every lag avoids giving DL an identity vocabulary unavailable to ML.
    """
    v=np.arange(w.x.shape[1])[None]<w.lengths[:,None]
    den=w.lengths[:,None]
    mean=(w.x*v[...,None]).sum(1)/den
    sd=np.sqrt(((w.x-mean[:,None])**2*v[...,None]).sum(1)/den)
    last=w.x[np.arange(len(w.lengths)),w.lengths-1]
    first=w.x[:,0]
    eye=np.eye(65,dtype=np.float32)
    return np.concatenate([w.x.reshape(len(w.x),-1),eye[w.items].reshape(len(w.x),-1),
                           mean,sd,last,first,w.context,eye[w.query_item],w.last[:,None]],axis=1).astype(np.float32)

def labels(truth,w,task='fraction'):
    key={'fraction':'true_fraction','success':'trial_success','skills':'skills'}[task]
    return truth[key][w.learners,w.times].copy()
