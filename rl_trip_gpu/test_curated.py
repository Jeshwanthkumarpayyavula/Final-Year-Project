"""Regression: Wayanad must offer enough real candidates for a multi-day trip."""
import unittest
from curated import candidates
from environment import Request,TripEnv,run_plan
class CuratedChecks(unittest.TestCase):
 def test_three_day_wayanad(self):
  loc,places=candidates('Wayanad')
  env=TripEnv(loc,places,Request(days=3,people=4,budget=30000,hours=7,transport='own_car',intercity=750))
  p=run_plan(env)
  for day in range(1,4):self.assertGreaterEqual(sum(v['day']==day for v in p['visits']),2)
  self.assertEqual(len(p['visits']),len({v['id'] for v in p['visits']}))
  for v in p['visits']:
   idx=next(i for i,x in enumerate(env.places) if x['id']==v['id'])+1
   self.assertLessEqual(v['finish']+env.minutes[idx,0],960+.001)
if __name__=='__main__':unittest.main()
