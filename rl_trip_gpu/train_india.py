"""Reproducible CSV-based PPO experiment; simulated geometry, city-disjoint splits."""
import json,time,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from india_dataset import records,SOURCE
from environment import Request,TripEnv,run_plan,hybrid_plan
from torch_agents import PPO,DEVICE

def run(episodes=1000):
    rows=records();cities=sorted({r['city'] for r in rows});rng=np.random.default_rng(2026);rng.shuffle(cities)
    n=len(cities);splits={'train':cities[:int(n*.7)],'validation':cities[int(n*.7):int(n*.85)],'test':cities[int(n*.85):]}
    out=Path('outputs/india_experiment');out.mkdir(parents=True,exist_ok=True)
    def make(city,index=0):
        seed=int(hashlib.sha256(city.encode()).hexdigest()[:8],16);random=np.random.default_rng(seed)
        places=[dict(r,lat=13+random.uniform(-.08,.08),lon=80+random.uniform(-.08,.08)) for r in rows if r['city']==city][:16]
        req=Request(destination=city,days=1+index%3,budget=[7000,12000,20000][index%3],food=300,hotel=800,intercity=400,interests=[['heritage','nature'],['culture','museum'],['nature','museum']][index%3])
        return TripEnv({'name':city,'lat':13.,'lon':80.},places,req)
    def score(agent):return float(np.mean([run_plan(make(c,i),agent)['reward'] for i,c in enumerate(splits['validation'])]))
    agent=PPO();buffer=[];logs=[];best=-float('inf');start=time.perf_counter();path=Path('models/ppo_india_experimental.pt')
    for ep in range(episodes):
        e=make(splits['train'][ep%len(splits['train'])],ep);obs=e.reset()
        while not e.done:
            mask=e.mask();a,lp,v=agent.act(obs,mask);nxt,reward,done=e.step(a);buffer.append(dict(obs=obs,mask=mask,action=a,logp=lp,value=v,reward=reward,done=done));obs=nxt
        if (ep+1)%32==0 or ep==episodes-1:agent.update(buffer);buffer=[]
        val=None
        if (ep+1)%100==0 or ep==episodes-1:
            val=score(agent)
            if val>best:best=val;agent.save(path)
            print('Episode',ep+1,'validation',round(val,3),flush=True)
        logs.append(dict(episode=ep+1,reward=e.total_reward,validation_reward=val))
    agent=PPO.load(path);old=PPO.load('models/ppo_best.pt');results=[]
    for method in ['Greedy','Original PPO','India PPO','India Hybrid']:
        for i,city in enumerate(splits['test']):
            p=hybrid_plan(lambda:make(city,i),agent) if method=='India Hybrid' else run_plan(make(city,i),None if method=='Greedy' else old if method=='Original PPO' else agent)
            results.append(dict(method=method,city=city,reward=p['reward'],plan_found=int(p['feasible']),places=len(p['visits']),budget_violation=int(not p['initial_base_exceeds_budget'] and p['estimated_total']>p['budget']+.01)))
    pd.DataFrame(logs).to_csv(out/'training.csv',index=False);df=pd.DataFrame(results);df.to_csv(out/'predictions.csv',index=False);summary=df.groupby('method').mean(numeric_only=True);summary.to_csv(out/'metrics.csv');print(summary)
    (out/'metadata.json').write_text(json.dumps(dict(rows=len(rows),cities=n,splits=splits,episodes=episodes,seed=2026,device=str(DEVICE),seconds=time.perf_counter()-start,sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),limitations='City-disjoint single-seed synthetic experiment. Coordinates/travel distances are simulated because CSV lacks coordinates. Fees are undated. Not evidence of real itinerary quality. Original checkpoint preserved; new model not automatically deployed.'),indent=2))
if __name__=='__main__':run()
