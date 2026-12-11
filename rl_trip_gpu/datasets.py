"""Export disjoint synthetic scenarios as visible train/validation/test files."""
from pathlib import Path
from dataclasses import asdict
import json,numpy as np,pandas as pd
from environment import Request,CATEGORIES
from demo_data import demo

def create_datasets(root='datasets'):
    root=Path(root);root.mkdir(exist_ok=True)
    for split,n,seed in [('train',160,11),('validation',40,22),('test',60,33)]:
        rng=np.random.default_rng(seed);rows=[]
        for i in range(n):
            r=Request(days=int(rng.integers(1,4)),budget=float(rng.choice([3500,5000,7000,10000])),hours=float(rng.choice([3,5,7])),food=300,hotel=800,intercity=400,shopping=float(rng.choice([0,300,600])),extras=100,interests=rng.choice(CATEGORIES,size=int(rng.integers(1,4)),replace=False).tolist())
            rows.append({'scenario_id':f'{split}-{i:04d}','split':split,'request':asdict(r)})
        (root/f'{split}.json').write_text(json.dumps(rows,indent=2))
        pd.DataFrame([{'scenario_id':x['scenario_id'],**x['request']} for x in rows]).to_csv(root/f'{split}.csv',index=False)
    loc,pois=demo('Chennai');(root/'pois.json').write_text(json.dumps({'location':loc,'places':pois},indent=2));pd.DataFrame(pois).to_csv(root/'pois.csv',index=False)
    (root/'README.md').write_text('Synthetic request scenarios over six Chennai demo attractions. This is not a real traveller dataset. Train/validation/test have separate scenario IDs and independent random seeds. Small discrete configurations can overlap; these are not independent held-out cities/users. POI prices are illustrative. Validation selects a checkpoint; test is reserved for the final report. Do not report these as field results.')
    return {s:load_split(s,root) for s in ['train','validation','test']}

def load_split(split,root='datasets'):return [Request(**r['request']) for r in json.loads((Path(root)/f'{split}.json').read_text())]
if __name__=='__main__':print({k:len(v) for k,v in create_datasets().items()})
