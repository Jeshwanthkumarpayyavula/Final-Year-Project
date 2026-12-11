import json,time,argparse
from pathlib import Path
import numpy as np,pandas as pd
from datasets import create_datasets,load_split
from demo_data import demo
from environment import TripEnv,run_plan,hybrid_plan,travel_matrix
from torch_agents import PPO,DEVICE

def factory(reqs):
    loc,places=demo('Chennai');places=sorted(places,key=lambda p:p['id']);matrix=travel_matrix(loc,places)
    return lambda i:TripEnv(loc,places,reqs[i%len(reqs)],matrix=matrix)
def score(agent,reqs):
    make=factory(reqs);return np.mean([run_plan(make(i),agent)['reward'] for i in range(len(reqs))])
def train(episodes=1000):
    create_datasets();reqs=load_split('train');validation=load_split('validation');make=factory(reqs)
    Path('models').mkdir(exist_ok=True);Path('outputs').mkdir(exist_ok=True)
    agent=PPO();records=[];logs=[];best=-float('inf');start=time.perf_counter()
    print('Device:',DEVICE,flush=True)
    for ep in range(episodes):
        env=make(ep);obs=env.reset()
        while not env.done:
            mask=env.mask();a,lp,v=agent.act(obs,mask);nxt,r,done=env.step(a)
            records.append(dict(obs=obs,mask=mask,action=a,logp=lp,value=v,reward=r,done=done));obs=nxt
        if (ep+1)%32==0 or ep==episodes-1:agent.update(records);records=[]
        val=None
        if (ep+1)%100==0 or ep==episodes-1:
            val=float(score(agent,validation))
            if val>best:best=val;agent.save('models/ppo_best.pt')
            print(f'Episode {ep+1}: validation reward {val:.3f}',flush=True)
        logs.append(dict(episode=ep+1,reward=env.total_reward,validation_reward=val))
    pd.DataFrame(logs).to_csv('outputs/training.csv',index=False)
    Path('outputs/training_metadata.json').write_text(json.dumps({'device':str(DEVICE),'episodes':episodes,'training_cases':160,'validation_cases':40,'test_cases':60,'seconds':time.perf_counter()-start,'best_validation_reward':best,'status':'Synthetic experiment; not a field study'},indent=2))
    return PPO.load('models/ppo_best.pt')
def test():
    agent=PPO.load('models/ppo_best.pt');reqs=load_split('test');make=factory(reqs);rows=[]
    for method in ['Greedy','PPO','Hybrid']:
        for i in range(len(reqs)):
            start=time.perf_counter();env=make(i);p=hybrid_plan(lambda:make(i),agent) if method=='Hybrid' else run_plan(env,agent if method=='PPO' else None)
            rows.append({'method':method,'scenario_id':f'test-{i:04d}','reward':p['reward'],'preference_fit':p['preference_fit'],'estimated_budget_violation':int(not p['initial_base_exceeds_budget'] and p['estimated_total']>p['budget']+.01),'plan_found':int(p['feasible']),'places':len(p['visits']),'latency_ms':(time.perf_counter()-start)*1000})
    d=pd.DataFrame(rows);d.to_csv('outputs/test_predictions.csv',index=False);summary=d.groupby('method').mean(numeric_only=True);summary.to_csv('outputs/test_metrics.csv');print(summary.to_string());return summary
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--episodes',type=int,default=1000);p.add_argument('--test-only',action='store_true');a=p.parse_args()
    if not a.test_only:train(a.episodes)
    test()
