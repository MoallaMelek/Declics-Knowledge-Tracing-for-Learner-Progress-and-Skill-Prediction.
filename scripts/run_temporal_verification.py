"""Reuse the existing historical temporal experiment, in a new output directory only."""
from pathlib import Path
import argparse,copy,json,hashlib,math
import numpy as np
import torch
from axis7 import cloud_training as c
from axis7.phase7_research import train_representation,gap_encode


def run(archive,output):
    output=Path(output)
    if output.exists() and (output/'protocol.json').exists():raise ValueError('Use a fresh historical verification folder')
    output.mkdir(parents=True,exist_ok=True)
    plan={'source':'yousician','source_time':'verified days_since_signup, aggregated by active signup day',
          'conditions':['gru','past_gaps'],'seeds':[42,17,83],'epochs':8,
          'implementation':'unchanged axis7.phase7_research.train_representation',
          'purpose':'New reproduction of historical no-gap versus past-gap experiment; no promotion or overwrite',
          'target':'next active day observed fraction of successful evaluated events',
          'archive_sha256':c.digest(archive),'selection':'minimum validation loss, test not used'}
    (output/'protocol.json').write_text(json.dumps(plan,indent=2))
    data=c.prepare('yousician',archive,output/'prepared.json.gz')
    people=data['learners'];times=[b['time']-a['time'] for rows in people.values() for a,b in zip(rows,rows[1:])]
    assert all(np.isfinite(times)) and min(times)>=0
    reports=[];causality=[]
    for seed in plan['seeds']:
        split=c.split_learners(people,seed);items=c.fit_items(people,split['train'])
        assert not set(split['train'])&set(split['test'])
        rows=next(rs for rs in people.values() if len(rs)>=4)
        a=gap_encode(rows,1,items,'past_gaps');changed=copy.deepcopy(rows);changed[2]['time']+=1000;changed[3]['obs']=[[0,0.,1.]]
        b=gap_encode(changed,1,items,'past_gaps')
        # At slot 2, only the timestamps of slots 0 and 1 are eligible.
        assert all(np.array_equal(x[:3],y[:3]) for x,y in zip(a[:4],b[:4]))
        causality.append({'seed':seed,'future_timestamp_and_label_mutation_test':'passed'})
        for condition in plan['conditions']:
            report,_,_,_,_=train_representation(data,seed,condition,output/f'seed-{seed}'/condition,epochs=plan['epochs'])
            reports.append(report)
    summary={'status':'complete','provenance':'real_historical_reproduction','source':'Yousician',
             'time_field':'days_since_signup; relative days, not invented session-index intervals',
             'active_day_intervals':{'count':len(times),'min':min(times),'max':max(times),'median':float(np.median(times))},
             'causality_checks':causality,'runs':reports,'historical_registry_changed':False,
             'Violin_AR_calendar_gaps_available':False,
             'limitations':['Six new runs do not overwrite original benchmarks','Past gaps are features, not a causal forgetting estimate',
                            'TimeAware learned-decay support is tested separately; no calendar decay claimed on Violin AR']}
    (output.parent/'temporal-verification.json').write_text(json.dumps(summary,indent=2));return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True);p.add_argument('--output',default='artifacts/multimodal/temporal-20261207-v1')
    a=p.parse_args();s=run(a.archive,a.output);print(json.dumps({'status':s['status'],'runs':len(s['runs'])}))
