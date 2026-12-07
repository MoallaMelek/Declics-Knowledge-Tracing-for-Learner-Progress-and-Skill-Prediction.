"""Causal features for continuous gesture outcomes; no recoding PD into successes/failures."""
from __future__ import annotations
from datetime import datetime
import math
import numpy as np
from .contracts import Unavailable

FRAGMENTS=('F1','F2','F3','F4')
HISTORY_NAMES=('previous_PD','previous_dSI','previous_coverage_PD','previous_trial_fraction','previous_PD_change')


def temporal_gaps(rows):
    """Only elapsed calendar intervals actually observed; missing dates have a separate mask."""
    result=[]
    for i,r in enumerate(rows):
        a=rows[i-1].get('timestamp') if i else None;b=r.get('timestamp')
        if not a or not b:result.append([0.,0.]);continue
        a=datetime.fromisoformat(a.replace('Z','+00:00'));b=datetime.fromisoformat(b.replace('Z','+00:00'))
        if a.tzinfo is None or b.tzinfo is None:raise ValueError('Timezone-aware verified timestamps required')
        days=(b-a).total_seconds()/86400
        if days<0:raise ValueError('Chronology reversed')
        result.append([math.log1p(days),1.])
    return np.asarray(result,np.float32)


def causal_sample(sequence,cutoff,references,condition='H',*,with_label=False):
    if condition not in ('H','HS','HC','HSC'):raise ValueError('Unknown information condition')
    if cutoff<1 or cutoff>=len(sequence['rows']):raise ValueError('A future trial with nonempty past is required')
    past=sequence['rows'][:cutoff]
    # Structural identity of the future exercise is known; its outcome/coverage/audio is never read here.
    history=[]
    for i,r in enumerate(past):
        history.append([r['PD'],r['dSI'],r['coverage_PD'],r['trial']/4,
                        r['PD']-past[i-1]['PD'] if i else 0.])
    c=np.asarray(history,np.float32)
    if not np.isfinite(c).all():raise ValueError('Nonfinite observed history')
    context=[(past[-1]['trial']+1)/4,float(sequence['condition']=='3D'),
             *[float(sequence['fragment']==f) for f in FRAGMENTS]]
    if 'S' in condition:
        context+=list(references[sequence['fragment']]['features'])
    if 'C' in condition:
        if not all(r.get('coordination_available') and r.get('coordination') and r.get('coordination_provenance')=='real' for r in past):
            raise Unavailable('coordination_unavailable','HC/HSC experiments require real completed-trial coordination features')
        extra=[]
        for r in past:
            v=r['coordination'];extra.append([v['signed_median_ms'],v['median_absolute_ms'],v['mad_ms'],v['observed_within_fraction'],1.])
        c=np.concatenate([c,np.asarray(extra,np.float32)],axis=1)
    out={'id':f"{sequence['id']}:T{cutoff+1}",'learner':sequence['learner'],'cutoff':cutoff,
         'history':c,'context':np.asarray(context,np.float32),'gaps':temporal_gaps(past),
         'item':FRAGMENTS.index(sequence['fragment'])+1}
    if with_label:
        y=sequence['rows'][cutoff]['PD']
        if not math.isfinite(y):raise ValueError('Nonfinite target cannot be imputed')
        out['target']=float(y)
    return out


class TrainNormalizer:
    def fit(self,samples):
        h=np.concatenate([s['history'] for s in samples]);c=np.stack([s['context'] for s in samples])
        self.hm=h.mean(0);self.hs=np.maximum(h.std(0),1e-6)
        self.cm=c.mean(0);self.cs=np.maximum(c.std(0),1e-6)
        self.training_learners=sorted({s['learner'] for s in samples});return self

    def transform(self,sample):
        out=dict(sample);out['history']=(sample['history']-self.hm)/self.hs
        out['context']=(sample['context']-self.cm)/self.cs;return out

    def state(self):
        return {k:getattr(self,k).tolist() for k in ('hm','hs','cm','cs')}|{'training_learners':self.training_learners}

    @classmethod
    def from_state(cls,d):
        n=cls()
        for k in ('hm','hs','cm','cs'):setattr(n,k,np.asarray(d[k],np.float32))
        n.training_learners=d['training_learners'];return n


def ml_vector(sample,max_history=3):
    h=sample['history'];pad=np.zeros((max_history,h.shape[1]),np.float32);mask=np.zeros(max_history,np.float32)
    pad[:len(h)]=h;mask[:len(h)]=1
    return np.concatenate([pad.ravel(),mask,sample['context']])
