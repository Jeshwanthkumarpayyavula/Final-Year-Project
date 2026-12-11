"""Persistent preference adaptation, cost correction and validated PPO feedback."""
import json,hashlib,uuid,copy,math
from pathlib import Path
import numpy as np
from environment import CATEGORIES

class FeedbackStore:
    def __init__(self,root='user_data'):self.root=Path(root);self.root.mkdir(exist_ok=True)
    def path(self,user):return self.root/(hashlib.sha256(user.encode()).hexdigest()[:24]+'.json')
    def read(self,user):
        p=self.path(user)
        return json.loads(p.read_text()) if p.exists() else {'profile':None,'calibration':1.,'plans':{},'feedback_rounds':0}
    def write(self,user,data):
        p=self.path(user);temp=p.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2));temp.replace(p)
    def save_plan(self,user,plan):
        d=self.read(user);pid=uuid.uuid4().hex;d['plans'][pid]={'plan':plan,'feedback':None};self.write(user,d);return pid
    def apply(self,user,pid,actual,rating,category_ratings=None,skipped_ids=(),agent=None,validation_score=None):
        if not math.isfinite(actual) or actual<0 or rating not in range(1,6):raise ValueError('Check actual spending and rating.')
        category_ratings=category_ratings or {}
        if any(k not in CATEGORIES or v not in range(1,6) for k,v in category_ratings.items()):raise ValueError('Category ratings must be 1 to 5 for valid categories.')
        d=self.read(user);entry=d['plans'].get(pid)
        if entry is None:raise ValueError('Plan does not belong to this profile.')
        if entry['feedback'] is not None:raise ValueError('Feedback already applied.')
        p=entry['plan'];weights=np.array(d['profile'] if d['profile'] is not None else [1 if c in p['request']['interests'] else .25 for c in CATEGORIES])
        visited_categories={v['category'] for v in p['visits']}
        for cat in visited_categories:
            feedback=(category_ratings.get(cat,rating)-1)/4
            if any(v['id'] in skipped_ids and v['category']==cat for v in p['visits']):feedback=0.
            j=CATEGORIES.index(cat);weights[j]=np.clip(.75*weights[j]+.25*feedback,.05,1)
        uncertain=p['estimated_total']-p['confirmed_fixed']-p['breakdown']['contingency']
        ratio=max(0,actual-p['confirmed_fixed'])/max(1,uncertain)
        d['calibration']=float(np.clip(d['calibration']*(.8+.2*ratio),1,3));d['profile']=weights.tolist();d['feedback_rounds']+=1
        reward=(rating-3)/2-2*max(0,actual-p['budget'])/p['budget']-.5*bool(skipped_ids)
        policy_update='Not attempted: requires a sampled PPO plan, matching checkpoint and a validation function.'
        # Deterministic argmax plans are not on-policy PPO samples; do not mislabel updates.
        if agent is not None and p.get('stochastic') and p.get('policy_kind')=='PPO' and p.get('policy_version')==agent.fingerprint() and validation_score is not None:
            records=copy.deepcopy(p['trajectory'])
            if records:
                records[-1]['reward']+=reward
                snapshot=copy.deepcopy(agent);before=float(validation_score(agent));agent.update(records,epochs=2);after=float(validation_score(agent))
                if after+1e-8<before:
                    agent.__dict__=snapshot.__dict__;policy_update='Rejected: mean simulator validation reward decreased.'
                else:policy_update='Accepted: mean simulator validation reward did not decrease.'
        f={'actual':actual,'rating':rating,'terminal_feedback_reward':reward,'calibration':d['calibration'],'policy_update':policy_update,'category_ratings':category_ratings,'skipped_ids':list(skipped_ids)}
        entry['feedback']=f;self.write(user,d);return f
    def delete(self,user):self.path(user).unlink(missing_ok=True)
