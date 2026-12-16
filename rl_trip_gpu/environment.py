"""Trip environment: candidate POI actions plus END_DAY, with hard estimate masks."""
from dataclasses import dataclass, field, asdict
import math, numpy as np
from api import distance

CATEGORIES=['heritage','nature','culture','museum']
MAX_PLACES=16  # fixed neural-network size; live candidates are capped visibly
OBS_SIZE=12+MAX_PLACES*11
ACTIONS=MAX_PLACES+1
END_DAY=MAX_PLACES

@dataclass
class Request:
    destination: str='Chennai'
    start_date: str='2026-10-09'
    days: int=2
    people: int=1
    budget: float=7000
    hours: float=7
    food: float=500
    hotel: float=1500
    intercity: float=1000
    transport: str='public'
    interests: list=field(default_factory=lambda:['heritage','nature'])
    shopping: float=0
    extras: float=0
    nights: int=-1
    def validate(self):
        for x in [self.budget,self.hours,self.food,self.hotel,self.intercity,self.shopping,self.extras]:
            if not math.isfinite(x) or x<0: raise ValueError('Costs and hours must be finite and nonnegative.')
        if self.budget<=0 or not 1<=self.days<=14 or not 1<=self.people<=20 or not 1<=self.hours<=12: raise ValueError('Invalid budget, days, travellers or hours.')
        if not isinstance(self.nights,int) or not -1<=self.nights<=30:raise ValueError('Invalid hotel nights.')
        if self.transport not in ['walk','public','cab','own_car']: raise ValueError('Invalid transport.')
        if any(c not in CATEGORIES for c in self.interests): raise ValueError('Unknown interest category.')
        from datetime import date
        date.fromisoformat(self.start_date)
        return self

def travel_matrix(location,places,mode='public',use_ors=False):
    """Compute once per request; reuse during all training episodes. Index 0 is base."""
    points=[location]+places; n=len(points); km=np.zeros((n,n)); mins=np.zeros((n,n))
    for i,a in enumerate(points):
        for j,b in enumerate(points):
            if i==j: continue
            km[i,j]=distance(a,b)*1.4
            speed=4 if mode=='walk' else 18 if mode=='public' else 25
            mins[i,j]=km[i,j]/speed*60+(10 if mode=='public' else 0)
    source='Geometric road-distance estimate; public transport is not timetable based'
    if use_ors:
        import os
        from api import request
        if not os.getenv('ORS_API_KEY'): raise ValueError('ORS_API_KEY is not configured.')
        profile='foot-walking' if mode=='walk' else 'driving-car'
        try:
            # One matrix request instead of hundreds of route calls.
            x=request(f'https://api.openrouteservice.org/v2/matrix/{profile}',method='POST',json={'locations':[[p['lon'],p['lat']] for p in points],'metrics':['distance','duration'],'units':'km'},headers_override={'Authorization':os.environ['ORS_API_KEY']})
            d=np.array(x['distances'],dtype=float);t=np.array(x['durations'],dtype=float)/60
            if d.shape!=km.shape or not np.isfinite(d).all() or not np.isfinite(t).all(): raise ValueError('Unreachable route in matrix.')
            km,mins=d,t; source='ORS road matrix; public-transit fares and service availability still estimated'
        except Exception:
            source='ORS unavailable; geometric distance/time fallback'
    return km,mins,source

class TripEnv:
    def __init__(self,location,places,req,profile=None,calibration=1.0,matrix=None):
        self.req=req.validate();self.location=location
        # Always use a reproducible order. Policy generalisation outside training city is unverified.
        self.places=sorted(places,key=lambda p:p['id'])[:MAX_PLACES];self.n=len(self.places)
        for p in self.places:
            if not math.isfinite(p['fee']) or p['fee']<0 or p['duration']<=0: raise ValueError('Invalid attraction cost/duration.')
        self.profile=np.array(profile if profile is not None else [1 if c in req.interests else .25 for c in CATEGORIES],dtype=float)
        if self.profile.shape!=(4,):raise ValueError('Profile must contain four category weights.')
        self.k=float(calibration)
        if not math.isfinite(self.k) or self.k<1 or self.k>3:raise ValueError('Calibration must be between 1 and 3.')
        self.km,self.minutes,self.route_source=matrix or travel_matrix(location,self.places,req.transport)
        self.reset()
    def reset(self):
        r=self.req;self.fixed=r.intercity*r.people+r.hotel*(r.days-1 if r.nights<0 else r.nights)+r.shopping+r.extras
        self.food=r.food*r.people*r.days*self.k;self.reserve=.1*r.budget
        self.initial=self.fixed+self.food+self.reserve;self.spent=self.initial
        self.day=1;self.clock=9*60.;self.current=0;self.used=set();self.visits=[];self.trajectory=[];self.total_travel=0.;self.total_reward=0.;self.done=self.initial>r.budget or self.n==0
        self.seen_categories=set();return self.observe()
    def fare(self,i,j):
        if i==j or self.req.transport in ['walk','own_car']:return 0.
        km=self.km[i,j]
        return (max(20,km*4)*self.req.people if self.req.transport=='public' else max(80,km*18))*self.k
    def estimate(self,j):
        p=self.places[j];idx=j+1
        arrive=self.clock+self.minutes[self.current,idx]
        # Known numeric demo/user hours are enforced. Unknown live hours remain unverified.
        arrive=max(arrive,float(p.get('open_min',9*60)))
        finish=arrive+p['duration'];return_cost=self.fare(idx,0)
        cost=p['fee']*self.req.people*self.k+self.fare(self.current,idx)
        time_ok=finish<=p.get('close_min',24*60) and finish+self.minutes[idx,0]<=9*60+self.req.hours*60
        money_ok=self.spent+cost+return_cost<=self.req.budget+1e-8
        return arrive,finish,cost,time_ok and money_ok
    def mask(self):
        m=np.zeros(ACTIONS,dtype=bool)
        if self.done: m[END_DAY]=True;return m
        for j in range(self.n):
            if j not in self.used:m[j]=self.estimate(j)[3]
        m[END_DAY]=True;return m
    def observe(self):
        remaining=max(0,self.req.budget-self.spent)
        loc=[self.location]+self.places; cur=loc[self.current]
        base=[remaining/self.req.budget,(self.clock-540)/(self.req.hours*60),self.day/self.req.days,self.req.people/20,self.req.hours/12,self.n/MAX_PLACES,self.current/MAX_PLACES,len(self.used)/max(1,self.n),*self.profile]
        rows=[]
        for j in range(MAX_PLACES):
            if j>=self.n:rows.extend([0]*11);continue
            p=self.places[j];cat=CATEGORIES.index(p['category']);a,f,c,ok=self.estimate(j)
            rows.extend([1.,float(j in self.used),c/self.req.budget,p['duration']/(self.req.hours*60),self.minutes[self.current,j+1]/(self.req.hours*60),(p['lat']-cur['lat'])/2,(p['lon']-cur['lon'])/2,*[float(cat==i) for i in range(4)]])
        return np.clip(np.array(base+rows,dtype=np.float64),-5,5)
    def step(self,action):
        if self.done:raise ValueError('Episode has ended.')
        if not self.mask()[action]:raise ValueError('Invalid action masked by time, budget or visited constraints.')
        obs=self.observe();mask=self.mask();reward=0.
        if action==END_DAY:
            self.spent+=self.fare(self.current,0);self.total_travel+=self.minutes[self.current,0]
            # Idle penalty only when a valid visit was available; never force unaffordable visits.
            reward=-.2 if mask[:MAX_PLACES].any() else 0.
            self.day+=1;self.clock=540.;self.current=0
            self.done=self.day>self.req.days
        else:
            p=self.places[action];arrival,finish,cost,_=self.estimate(action)
            cat=CATEGORIES.index(p['category']);travel=self.minutes[self.current,action+1]
            reward=2*self.profile[cat]-.35*cost/self.req.budget-.25*travel/(self.req.hours*60)+(.15 if cat not in self.seen_categories else 0)
            self.visits.append(dict(**p,day=self.day,arrival=arrival,finish=finish,estimated_cost=cost,travel_minutes=travel))
            self.spent+=cost;self.total_travel+=travel;self.clock=finish;self.current=action+1;self.used.add(action);self.seen_categories.add(cat)
        self.total_reward+=reward
        self.trajectory.append({'obs':obs.tolist(),'mask':mask.tolist(),'action':int(action),'reward':float(reward)})
        return self.observe(),float(reward),self.done
    def result(self):
        match=np.mean([self.profile[CATEGORIES.index(p['category'])] for p in self.visits]) if self.visits else 0.
        return dict(destination=self.location['name'],request=asdict(self.req),visits=self.visits,estimated_total=round(self.spent,2),budget=self.req.budget,feasible=bool(bool(self.visits) and self.spent<=self.req.budget+.01),initial_base_exceeds_budget=self.initial>self.req.budget,breakdown={'intercity_return_travel':self.req.intercity*self.req.people,'hotel_stay':self.req.hotel*(self.req.days-1 if self.req.nights<0 else self.req.nights),'food':self.food,'shopping':self.req.shopping,'taxes_and_other':self.req.extras,'attractions_and_local_transport':max(0,self.spent-self.initial),'contingency':self.reserve},confirmed_fixed=self.fixed,reward=self.total_reward,preference_fit=float(match),travel_minutes=self.total_travel,diversity=len(self.seen_categories),route_source=self.route_source,trajectory=self.trajectory,warnings=['Prices and transport costs are estimates, not booking quotes.','Live opening hours are not parsed; only numeric demo/user hours are enforced.','Candidate set is capped at 16 places. All famous places may not fit.','Centre-based routing; meal breaks and multi-vehicle cab fares are not modelled.'])

def run_plan(env,policy=None,method='greedy',stochastic=False):
    obs=env.reset()
    while not env.done:
        mask=env.mask();valid=np.flatnonzero(mask[:MAX_PLACES])
        if policy is not None:a,logp,value=policy.act(obs,mask,deterministic=not stochastic)
        elif not len(valid):a=END_DAY
        elif method=='random':a=int(np.random.choice(valid))
        elif method=='nearest':a=int(min(valid,key=lambda j:env.km[env.current,j+1]))
        else:
            def score(j):
                p=env.places[j];_,_,cost,_=env.estimate(j);travel=env.minutes[env.current,j+1]
                utility = 2*env.profile[CATEGORIES.index(p['category'])]-.35*cost/env.req.budget-.25*travel/(env.req.hours*60)
                return bool(p.get('user_selected')), utility
            a=int(max(valid,key=score))
        obs,_,_=env.step(a)
        if policy is not None:
            env.trajectory[-1].update(logp=logp,value=value,done=env.done)
    result=env.result()
    result['stochastic']=bool(stochastic)
    result['policy_kind']=policy.kind if policy is not None else 'Greedy'
    result['policy_version']=policy.fingerprint() if policy is not None and policy.kind=='PPO' else None
    return result


def hybrid_plan(make_env,agent=None,stochastic=False,*,prefer_coverage=False):
    """Use the learned policy only when it beats the constrained greedy objective.
    This quality gate checks estimated utility, not real satisfaction.
    A sampled PPO plan must be used directly for on-policy feedback learning.
    """
    baseline=run_plan(make_env())
    if agent is None:
        baseline['selected_by']='Greedy — train/load PPO to enable hybrid selection';return baseline
    learned=run_plan(make_env(),agent,stochastic=stochastic)
    if stochastic:
        learned['selected_by']='Sampled PPO for feedback learning';return learned
    def score(plan):
        visits = plan['visits']
        coverage = min(len(visits), 3 * plan['request']['days']) if prefer_coverage else 0
        return sum(bool(p.get('user_selected')) for p in visits), coverage, plan['reward']

    best=learned if score(learned)>=score(baseline) else baseline
    best['selected_by']='PPO' if best is learned else 'Greedy fallback: selected stops or estimated utility'
    return best
