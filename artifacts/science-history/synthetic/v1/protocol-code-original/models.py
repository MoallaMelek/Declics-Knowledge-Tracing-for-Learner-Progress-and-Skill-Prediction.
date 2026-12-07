"""Versioned adaptations of EnhancedGRU for a new continuous musical target.

Reuses its GRU and item-embedding design, never historical checkpoint weights or calibration.
"""
from __future__ import annotations
import copy,time
import numpy as np
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence

class MusicalGRU(nn.Module):
    def __init__(self,features,context,hidden=24,variant='enhanced',task='fraction'):
        super().__init__();self.variant=variant;self.task=task
        self.item=nn.Embedding(65,8,padding_idx=0)
        self.encoder=nn.GRU(features+8,hidden,batch_first=True)
        self.decay=nn.Parameter(torch.full((hidden,),-3.)) if variant=='time' else None
        self.output=nn.Sequential(nn.Linear(hidden+8+context+(0 if variant=='standard' else 2),hidden),
                                  nn.Tanh(),nn.Linear(hidden,1))
        if variant=='residual':nn.init.zeros_(self.output[-1].weight);nn.init.zeros_(self.output[-1].bias)

    def forward(self,x,items,context,query_item,lengths,last,*,representation=False):
        if self.variant=='standard':
            x=x.clone();x[:,:,1:3]=0
        memory=torch.cat([x,self.item(items)],dim=-1)
        packed=pack_padded_sequence(memory,lengths.cpu(),batch_first=True,enforce_sorted=False)
        _,h=self.encoder(packed);h=h[-1]
        # Temporal variant receives historical log gaps, plus query-gap decay.
        # It is a documented query-decay adaptation, not a reproduction of clinical T-LSTM.
        if self.decay is not None:h=h*torch.exp(-nn.functional.softplus(self.decay)*context[:,-1:])
        if representation:return h
        fields=[h,self.item(query_item),context]
        if self.variant!='standard':
            counts=x[torch.arange(len(x)),lengths-1,1:3];fields.append(counts)
        raw=self.output(torch.cat(fields,dim=-1)).squeeze(-1)
        if self.task=='success':return raw
        return (last+raw).clamp(0,1) if self.variant=='residual' else torch.sigmoid(raw)

def tensors(w):
    return [torch.from_numpy(np.asarray(v)).float() if name in ('x','context','last') else torch.from_numpy(np.asarray(v)).long()
            for name,v in [('x',w.x),('items',w.items),('context',w.context),('query_item',w.query_item),('lengths',w.lengths),('last',w.last)]]

def predict(model,w,*,representation=False,batch=512):
    model.eval();out=[]
    with torch.no_grad():
        for start in range(0,len(w.x),batch):
            data=tensors(w.subset(slice(start,start+batch)))
            out.append(model(*data,representation=representation).numpy())
    return np.concatenate(out)

def fit_gru(train,y,validation,vy,seed=42,variant='enhanced',task='fraction',epochs=14,hidden=24):
    torch.manual_seed(seed);rng=np.random.default_rng(seed)
    model=MusicalGRU(train.x.shape[-1],train.context.shape[-1],hidden,variant,task)
    opt=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.001)
    lossfn=nn.BCEWithLogitsLoss() if task=='success' else nn.MSELoss()
    data=tensors(train);target=torch.tensor(y,dtype=torch.float32)
    best=None;best_loss=float('inf');history=[];stale=0;started=time.perf_counter()
    for epoch in range(epochs):
        model.train();order=rng.permutation(len(y));total=0
        for start in range(0,len(y),128):
            ids=order[start:start+128];opt.zero_grad()
            pred=model(*(v[ids] for v in data));loss=lossfn(pred,target[ids]);loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),2);opt.step();total+=float(loss.detach())*len(ids)
        vp=predict(model,validation)
        vloss=float(np.mean(np.logaddexp(0,vp)-vy*vp)) if task=='success' else float(np.mean((vp-vy)**2))
        history.append({'epoch':epoch+1,'train_loss':total/len(y),'validation_loss':vloss})
        if vloss<best_loss-1e-7:best_loss=vloss;best=copy.deepcopy(model.state_dict());stale=0
        else:stale+=1
        if stale>=4:break
    model.load_state_dict(best)
    return model,{'epochs':history,'seed':seed,'variant':variant,'task':task,'seconds':time.perf_counter()-started,
                  'hidden':hidden,'features':train.x.shape[-1],'context':train.context.shape[-1]}
