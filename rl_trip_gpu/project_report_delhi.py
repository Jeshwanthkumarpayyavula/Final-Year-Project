"""Run the New Delhi report scenario through the project's Flask planner."""
from server import app


def main():
    # The built-in catalogue uses the key Delhi for the New Delhi destination.
    trip = {
        'origin': 'Chennai', 'destination': 'Delhi',
        'start_date': '2026-12-05', 'days': 5, 'people': 2, 'hours': 7,
        'budget_mode': 'target', 'budget': 40000,
        'intercity_mode': 'flight', 'local_mode': 'public',
        'rooms': 1, 'nights': 4, 'hotel': 1500, 'food': 700,
        'shopping': 2500, 'extras': 1000, 'interests': ['nature', 'heritage'],
        'destination_mode': 'offline', 'user': 'delhi-report-demo', 'save': False,
    }
    with app.test_client() as client:
        directory = client.get('/api/attractions/search', query_string={'q': 'New Delhi'})
        if directory.status_code != 200:
            raise RuntimeError('Destination lookup failed')
        response = client.post('/api/plan', json=trip)
        if response.status_code != 200:
            raise RuntimeError(response.get_json()['error'])
        plan = response.get_json()['plan']

    print(f"{plan['origin']} to New Delhi")
    print(f"Directory result: {directory.get_json()['kind']}")
    print(f"Group estimate: INR {plan['estimated_total']:,.2f}")
    print(f"Budget match: {plan['budget_match']}%, gap: INR {plan['budget_gap']:,.2f}")
    print(f"Scheduled stops: {len(plan['visits'])}")
    for day in plan['daily_schedule']:
        stops = [item['label'] for item in day['schedule'] if item['kind'] == 'visit']
        print(f"Day {day['day']}: {', '.join(stops) or 'No scheduled stops'}")
    assert plan['feasible'] and len(plan['daily_schedule']) == 5
    assert plan['budget_gap'] == round(plan['estimated_total'] - trip['budget'], 2)
    assert plan['budget_match'] == round(100 * min(1, trip['budget'] / plan['estimated_total']), 1)


if __name__ == '__main__':
    main()
