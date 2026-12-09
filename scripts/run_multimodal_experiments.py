from pathlib import Path
import argparse,json
from axis7.multimodal.experiment import run

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',default='runtime/multimodal/dataset.json')
    p.add_argument('--output',default='artifacts/multimodal/violin-ar-20261207-v1')
    p.add_argument('--conditions',nargs='+',choices=['H','HS','HC','HSC'],default=['H','HS'])
    a=p.parse_args();result=run(a.dataset,a.output,conditions=tuple(a.conditions))
    print(json.dumps({'status':result['status'],'elapsed_seconds':result['elapsed_seconds'],
                      'primary':[{k:v for k,v in r.items() if k!='per_participant'} for r in result['primary']]},indent=2))
