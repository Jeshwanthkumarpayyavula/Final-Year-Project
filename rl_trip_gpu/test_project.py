"""Behaviour checks: accounting, constraints, adaptation, saved model and HTTP flows."""
import unittest,tempfile,json
from pathlib import Path
from demo_data import demo
from environment import Request,TripEnv,run_plan,hybrid_plan
from torch_agents import PPO,DEVICE
from feedback import FeedbackStore
from datasets import load_split
from budget import estimate_return_travel
from unittest.mock import patch

class Checks(unittest.TestCase):
    def test_automatic_guwahati_fills_each_day_without_live_lookup(self):
        import server

        with patch.object(server, 'attractions', side_effect=AssertionError('Unexpected live lookup')) as lookup:
            result = server.app.test_client().post('/api/plan', json={
                'origin': 'Chennai', 'destination': 'Guwahati, Assam',
                'days': 4, 'people': 2, 'save': False, 'selected_attractions': [],
            })
        lookup.assert_not_called()
        self.assertEqual(result.status_code, 200, result.json)
        visits = result.json['plan']['visits']
        self.assertTrue(all(sum(v['day'] == day for v in visits) >= 2 for day in range(1, 5)))
        self.assertEqual(len(visits), len({v['id'] for v in visits}))
        self.assertIn('Kamakhya Temple', {v['name'] for v in visits})

    def test_malformed_map_response_uses_offline_sights_in_automatic_mode(self):
        import server
        import requests

        provider_error = requests.exceptions.JSONDecodeError('Expecting value', '\n<error>', 1)
        client = server.app.test_client()
        with patch.object(server, 'dataset_discover', side_effect=provider_error):
            result = client.post('/api/plan', json={
                'origin': 'Chennai, Tamil Nadu', 'destination': 'Mysuru',
                'destination_mode': 'auto', 'days': 2, 'save': False,
            })
            self.assertEqual(result.status_code, 200, result.json)
            self.assertTrue(result.json['plan']['visits'])
            live = client.post('/api/plan', json={'destination': 'Mysuru', 'destination_mode': 'live'})
            self.assertEqual(live.status_code, 400, live.json)
            self.assertIn('live map provider sent an invalid response', live.json['error'])

    def test_public_demo_builds_trip_without_persisting_profiles(self):
        import server
        client = server.app.test_client()
        with patch.dict(server.app.config, PUBLIC_DEMO=True), patch.object(server.store, 'read') as read, patch.object(server.store, 'save_plan') as save:
            home = client.get('/').get_data(as_text=True)
            self.assertNotIn('budget_limit', home)
            self.assertIn('name="save" disabled', home)
            result = client.post('/api/plan', json={
                'origin': 'Chennai', 'destination': 'Mysuru', 'destination_mode': 'offline',
                'days': 2, 'people': 2, 'budget_mode': 'estimate',
                'save': True, 'sampled': True,
            })
            self.assertEqual(result.status_code, 200, result.json)
            self.assertFalse(result.json['saved'])
            self.assertGreater(result.json['plan']['estimated_total'], 0)
            self.assertTrue(result.json['plan']['visits'])
            self.assertIn('id="splitter"', home)
            for path in ('/api/train', '/api/feedback', '/api/explain'):
                self.assertEqual(client.post(path, json={}).status_code, 403)
            read.assert_not_called()
            save.assert_not_called()
    def test_group_accounting(self):
        loc,ps=demo('Mysuru');r=Request(destination='Mysuru',days=3,people=2,budget=30000,hotel=2200,nights=2,food=400,intercity=1200,shopping=1500,extras=700)
        p=run_plan(TripEnv(loc,ps,r));b=p['breakdown']
        self.assertEqual(b['hotel_stay'],4400);self.assertEqual(b['food'],2400);self.assertEqual(b['intercity_return_travel'],2400)
        self.assertAlmostEqual(sum(b.values()),p['estimated_total'],places=2);self.assertLessEqual(p['estimated_total'],r.budget+.01)
    def test_unaffordable_no_visits(self):
        loc,ps=demo('Chennai');p=run_plan(TripEnv(loc,ps,Request(budget=500)))
        self.assertTrue(p['initial_base_exceeds_budget']);self.assertFalse(p['feasible']);self.assertEqual(p['visits'],[])
    def test_daily_hours_and_no_repeats(self):
        loc,ps=demo('Chennai');r=Request(budget=15000,hours=3);e=TripEnv(loc,ps,r);p=run_plan(e)
        ids=[v['id'] for v in p['visits']];self.assertEqual(len(ids),len(set(ids)))
        for v in p['visits']:
            j=next(i for i,x in enumerate(e.places) if x['id']==v['id']);self.assertLessEqual(v['finish']+e.minutes[j+1,0],540+r.hours*60+.001)
    def test_long_offline_trip_spreads_visits_and_recalculates_costs(self):
        import server
        client = server.app.test_client()
        with patch.object(server, 'attractions', side_effect=AssertionError('Unexpected live lookup')) as lookup:
            response = client.post('/api/plan', json=dict(destination='Munnar', days=5, people=2, save=False))
        lookup.assert_not_called()
        self.assertEqual(response.status_code, 200, response.json)
        plan = response.json['plan']
        self.assertEqual(plan['candidate_count'], 10)
        self.assertEqual({v['day'] for v in plan['visits']}, set(range(1, 6)))
        self.assertGreater(len(plan['visits']), 5)
        self.assertEqual(len(plan['visits']), len({v['id'] for v in plan['visits']}))
        self.assertAlmostEqual(sum(day['estimated_total'] for day in plan['daily_schedule']), plan['estimated_total'], places=2)
        for day in plan['daily_schedule']:
            self.assertLessEqual(day['schedule'][-1]['end'], 9 * 60 + plan['request']['hours'] * 60)

    def test_explicit_selection_and_budget_still_limit_pacing(self):
        import server
        client = server.app.test_client()
        data = dict(destination='Ooty', days=5, budget=2000, nights=0, people=1, food=0,
                    selected_attractions=['Doddabetta Peak', 'Government Botanical Garden'],
                    destination_mode='offline', save=False)
        response = client.post('/api/plan', json=data)
        self.assertEqual(response.status_code, 200, response.json)
        plan = response.json['plan']
        self.assertEqual(plan['candidate_count'], 2)
        self.assertLessEqual(plan['estimated_total'], data['budget'])
        self.assertIn('free_day_reason', plan['daily_schedule'][-1])
        self.assertTrue({v['name'] for v in plan['visits']} <= set(data['selected_attractions']))

    def test_target_plan_keeps_days_when_the_base_cost_exceeds_target(self):
        import server
        with patch.object(server, 'policy', return_value=None):
            response = server.app.test_client().post('/api/plan', json=dict(
                destination='Munnar', destination_mode='offline', days=5, people=2,
                budget_mode='target', budget=12000, save=False))
        self.assertEqual(response.status_code, 200, response.json)
        plan = response.json['plan']
        self.assertEqual({v['day'] for v in plan['visits']}, set(range(1, 6)))
        self.assertEqual(plan['budget_target'], 12000)
        self.assertGreater(plan['budget_gap'], 0)
        self.assertAlmostEqual(plan['budget_match'], 1200000 / plan['estimated_total'], places=1)
        self.assertAlmostEqual(sum(day['estimated_total'] for day in plan['daily_schedule']), plan['estimated_total'], places=2)

    def test_target_uses_cheaper_stops_when_the_day_still_fits(self):
        import server
        with patch.object(server, 'policy', return_value=None):
            response = server.app.test_client().post('/api/plan', json=dict(
                destination='Chennai', destination_mode='offline', days=1, people=2,
                budget_mode='target', budget=1200, save=False))
        self.assertEqual(response.status_code, 200, response.json)
        plan = response.json['plan']
        self.assertTrue(plan['visits'])
        self.assertLessEqual(plan['estimated_total'], 1200)
        self.assertEqual(plan['budget_match'], 100)

    def test_destination_photo_uses_a_nearby_article_and_commons_license(self):
        import landmark_photos
        city = {'lat': 10.0, 'lon': 76.0}
        places = [{**city, 'name': 'Hill Fort'}, {**city, 'name': 'Lake Temple'}]
        article_pages = {'pages': [
            dict(title='Hill Fort', pageimage='Other.jpg', coordinates=[{'lat': 19, 'lon': 76}]),
            dict(title='Lake Temple', pageimage='Temple.jpg', coordinates=[city],
                 thumbnail={'source': 'https://thumb.wikimedia.org/Temple.jpg'}),
        ]}
        commons_pages = {'pages': [dict(title='File:Temple.jpg', imageinfo=[dict(
            mime='image/jpeg', descriptionurl='https://commons.wikimedia.org/wiki/File:Temple.jpg',
            extmetadata=dict(Artist={'value': '<a>Example author</a>'}, LicenseShortName={'value': 'CC BY 2.0'},
                             LicenseUrl={'value': 'https://creativecommons.org/licenses/by/2.0/'}))])]}
        with patch.object(landmark_photos, '_wiki_pages', side_effect=[article_pages, commons_pages]):
            photos = landmark_photos.destination_photos('Nearby town', city, places)
        self.assertEqual([p['title'] for p in photos], ['Lake Temple'])
        self.assertEqual((photos[0]['credit'], photos[0]['license']), ('Example author', 'CC BY 2.0'))

    def test_splits_and_checkpoint(self):
        sets=[set(r['scenario_id'] for r in json.loads(Path('datasets/'+s+'.json').read_text())) for s in ['train','validation','test']]
        self.assertEqual([len(s) for s in sets],[160,40,60]);self.assertFalse(sets[0]&sets[2])
        a=PPO.load('models/ppo_best.pt');self.assertEqual(next(a.actor.parameters()).device.type,DEVICE.type)
        with tempfile.TemporaryDirectory() as d:
            a.save(Path(d)/'x.pt');self.assertEqual(a.fingerprint(),PPO.load(Path(d)/'x.pt').fingerprint())
    def test_actual_overspend_adapts(self):
        loc,ps=demo('Chennai');p=run_plan(TripEnv(loc,ps,Request(budget=10000)))
        with tempfile.TemporaryDirectory() as d:
            f=FeedbackStore(d);pid=f.save_plan('x',p);out=f.apply('x',pid,p['estimated_total']*1.7,2)
            self.assertGreater(out['calibration'],1);self.assertIsNotNone(f.read('x')['profile'])
            with self.assertRaises(ValueError):f.apply('x',pid,1000,3)
    def test_sampled_ppo_update_and_validation(self):
        loc,ps=demo('Chennai');a=PPO.load('models/ppo_best.pt');p=run_plan(TripEnv(loc,ps,Request(budget=10000)),a,stochastic=True)
        with tempfile.TemporaryDirectory() as d:
            f=FeedbackStore(d);pid=f.save_plan('x',p);out=f.apply('x',pid,p['estimated_total'],5,agent=a,validation_score=lambda a:0.)
            self.assertIn('Accepted',out['policy_update'])
    def test_verified_return_quote(self):
        a,_=demo('Chennai');b,_=demo('Mysuru');p=estimate_return_travel(a,b,'train',3,quote=900)
        self.assertEqual(p['group_total'],2700)
    def test_http_plan_feedback_and_invalid(self):
        import server
        with tempfile.TemporaryDirectory() as d:
            old=server.store;server.store=FeedbackStore(d)
            try:
                c=server.app.test_client();self.assertEqual(c.get('/').status_code,200)
                data=dict(user='test',origin='Chennai',destination='Mysuru',budget=10000,days=2,people=1,rooms=1,nights=1,hotel=1500,food=500,shopping=1000,extras=300,save=True)
                r=c.post('/api/plan',json=data);self.assertEqual(r.status_code,200,r.json);p=r.json['plan']
                self.assertAlmostEqual(sum(p['breakdown'].values()),p['estimated_total'],places=2)
                self.assertEqual(c.post('/api/feedback',json=dict(token=r.json['token'],actual=11000,rating=2)).status_code,200)
                self.assertEqual(c.post('/api/plan',json={**data,'budget':-1}).status_code,400)
                self.assertEqual(c.get('/api/results').json['counts']['test'],60)
                self.assertEqual(c.get('/datasets/test.csv').status_code,200)
                self.assertEqual(c.get('/datasets/secret').status_code,404)
            finally:server.store=old
if __name__=='__main__':unittest.main()
