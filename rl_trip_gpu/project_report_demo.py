"""Run a five-day sample through the same Flask endpoint as the planner UI."""
from pathlib import Path
from collections import Counter
import csv

from server import app


def clock(minutes):
    hours, minutes = divmod(int(minutes), 60)
    return f'{hours:02}:{minutes:02}'


def main():
    request = {
        'origin': 'Chennai', 'destination': 'Munnar',
        'start_date': '2026-12-04', 'days': 5, 'people': 2, 'hours': 7,
        'destination_mode': 'offline', 'budget_mode': 'estimate',
        'intercity_mode': 'bus', 'local_mode': 'cab',
        'rooms': 1, 'nights': 4, 'hotel': 1500, 'food': 500,
        'shopping': 0, 'extras': 0, 'interests': ['nature', 'museum'],
        'user': 'report-demo', 'save': False,
    }
    with app.test_client() as client:
        response = client.post('/api/plan', json=request)
    payload = response.get_json()
    if response.status_code != 200:
        raise RuntimeError(payload['error'])

    plan = payload['plan']
    count_by_day = Counter(stop['day'] for stop in plan['visits'])
    print(f"{plan['origin']} to {plan['destination']}")
    print(f"Estimated group total: INR {plan['estimated_total']:,.2f}")
    print(f"Estimated per traveller: INR {plan['estimated_per_person']:,.2f}")
    print(f"Scheduled stops: {len(plan['visits'])} of {plan['candidate_count']} candidates")
    print(f"Days with stops: {len(count_by_day)}/{request['days']}")

    for day in plan['daily_schedule']:
        print(f"\nDay {day['day']} ({day['date']}) — INR {day['estimated_total']:,.2f}")
        for activity in day['schedule']:
            if activity['kind'] == 'visit':
                print(f"  {clock(activity['start'])}–{clock(activity['end'])}  {activity['label']}")
        if day.get('free_day_reason'):
            print(' ', day['free_day_reason'])

    print('\nBudget breakdown (INR)')
    for category, amount in plan['breakdown'].items():
        print(f"  {category.replace('_', ' '):<33} {amount:>9,.2f}")
    if any(visit.get('admission_known') is False for visit in plan['visits']):
        print('  Unknown admission fees are excluded from this estimate.')

    path = Path(__file__).with_name('outputs') / 'india_experiment' / 'metrics.csv'
    with path.open(encoding='utf-8', newline='') as file:
        print('\nSaved benchmark — 33 held-out CSV city simulations')
        for row in csv.DictReader(file):
            print(f"  {row['method']:<13} mean reward {float(row['reward']):.4f}")


if __name__ == '__main__':
    main()
