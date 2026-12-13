import unittest
from unittest.mock import patch
from excel_attractions import DATA,search,resolve

class WorkbookDirectoryChecks(unittest.TestCase):
    def test_import_and_every_search_index_entry(self):
        self.assertEqual(len(DATA['destinations']),452)
        self.assertEqual(sum(len(d['attractions']) for d in DATA['destinations']),6761)
        for row in DATA['search']:
            self.assertNotEqual(search(row['query'])['kind'],'none',row['query'])

    def test_aliases_states_and_whitespace(self):
        self.assertEqual(search('  OOTY  ')['name'],'Ooty')
        self.assertEqual(search('Alleppey')['name'],'Alappuzha')
        self.assertEqual(search('Periyar National Park')['name'],'Thekkady')
        self.assertEqual(search('Kerala')['kind'],'state')
        self.assertEqual(search('State / UT - Delhi')['kind'],'state')
        self.assertEqual(search('not-a-destination')['kind'],'none')

    def test_selection_limits_and_unlisted_names(self):
        match=search('Ooty')
        for selected in [[],match['attractions'][:17],['Unknown attraction'],'Doddabetta Peak']:
            with self.assertRaises(ValueError):resolve(match,selected)

    def test_curated_selection_does_not_need_network(self):
        with patch('api.geocode',side_effect=AssertionError('Unexpected network call')):
            _,places,missing=resolve(search('Ooty'),['Doddabetta Peak','Government Botanical Garden'])
        self.assertEqual(len(places),2)
        self.assertEqual(missing,[])

    def test_failed_and_distant_geocodes_are_not_scheduled(self):
        with patch('api.geocode_attraction',return_value=None):
            _,places,missing=resolve(search('Ooty'),['Doddabetta Peak','Glenmorgan'])
        self.assertEqual(len(places),1)
        self.assertEqual(missing,['Glenmorgan'])

    def test_named_point_rejects_city_center_and_administrative_matches(self):
        import api
        rows = [
            dict(result_type='city', name='Talakona Waterfall', lat=13.64, lon=79.42),
            dict(result_type='amenity', name='Talakona Waterfall', lat=13.62, lon=79.42),
            dict(result_type='amenity', name='Talakona Waterfall', lat=13.81, lon=79.21),
        ]
        api.geocode_attraction.cache_clear()
        self.addCleanup(api.geocode_attraction.cache_clear)
        with patch.dict('os.environ', {'GEOAPIFY_API_KEY':'mock'}), patch('api.request', return_value={'results':rows}):
            point = api.geocode_attraction('Talakona Waterfall','Tirupati','Andhra Pradesh',13.62,79.42)
        self.assertEqual(point, {'lat':13.81,'lon':79.21,'map_pin':True})

    def test_generic_stops_duplicate_pins_and_unknown_ticket(self):
        with patch('api.geocode_attraction', return_value={'lat':13.81,'lon':79.21,'map_pin':True}):
            _, places, missing = resolve(search('Tirupati'), [
                'Akasaganga Teertham','Silathoranam','City Shopping','Brahmotsavam Festival in Tirupati'
            ])
        self.assertEqual([p['name'] for p in places], ['Akasaganga Teertham'])
        self.assertEqual(places[0]['fee'], 0)
        self.assertFalse(places[0]['admission_known'])
        self.assertEqual(len(missing), 3)

    def test_http_selection(self):
        import server
        with patch.object(server,'policy',return_value=None):
            client=server.app.test_client()
            self.assertIn('Edakkal Caves',client.get('/api/attractions/search?q=Wayanad').json['attractions'])
            response=client.post('/api/plan',json={'destination':'Ooty','save':False,'selected_attractions':['Doddabetta Peak','Government Botanical Garden']})
            self.assertEqual(response.status_code,200,response.json)
            plan=response.json['plan']
            self.assertEqual(plan['candidate_count'],2)
            self.assertTrue(all(v['name'] in ['Doddabetta Peak','Government Botanical Garden'] for v in plan['visits']))

    def test_ahmedabad_plans_five_days_with_or_without_selections(self):
        import server

        chosen = [
            'Sabarmati Ashram', 'Sidi Saiyyed Mosque', 'Sabarmati Riverfront',
            'Auto World Vintage Car Museum', 'Science City Ahmedabad',
        ]
        client = server.app.test_client()
        for selected in ([], chosen):
            with self.subTest(selected=selected):
                response = client.post('/api/plan', json={
                    'destination': 'Ahmedabad, Gujarat', 'origin': 'Chennai',
                    'destination_mode': 'offline', 'days': 5, 'people': 2,
                    'save': False, 'selected_attractions': selected,
                })
                self.assertEqual(response.status_code, 200, response.json)
                plan = response.json['plan']
                self.assertEqual({visit['day'] for visit in plan['visits']}, {1, 2, 3, 4, 5})
                self.assertTrue(set(selected) <= {visit['name'] for visit in plan['visits']})
                self.assertGreater(len(plan['visits']), len(selected))
                if selected:
                    self.assertTrue(any(visit.get('planner_added') for visit in plan['visits']))
                self.assertAlmostEqual(sum(day['estimated_total'] for day in plan['daily_schedule']), plan['estimated_total'], places=2)

    def test_day_without_feasible_stop_has_optional_ideas(self):
        import server

        response = server.app.test_client().post('/api/plan', json={
            'destination': 'Ahmedabad', 'origin': 'Chennai',
            'destination_mode': 'offline', 'days': 3, 'hours': 1, 'save': False,
        })
        self.assertEqual(response.status_code, 200, response.json)
        first_day = response.json['plan']['daily_schedule'][0]
        self.assertFalse(first_day['schedule'])
        self.assertTrue(first_day['flexible_ideas'])
        self.assertTrue(all('Ahmedabad' in idea['search'] for idea in first_day['flexible_ideas']))

if __name__=='__main__':unittest.main()
