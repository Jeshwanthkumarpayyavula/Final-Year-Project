"""Format an already selected itinerary and allocate its group costs by day."""
from datetime import date, timedelta
from decimal import Decimal


def _split_paise(total, weights):
    """Split an integer amount proportionally, giving leftover paise to largest remainders."""
    weight = sum(weights)
    if not weight:
        weights = [1] * len(weights)
        weight = len(weights)
    shares = [Decimal(total) * value / weight for value in weights]
    whole = [int(share) for share in shares]
    priority = sorted(range(len(weights)), key=lambda i: shares[i] - whole[i], reverse=True)
    for i in priority[:total - sum(whole)]:
        whole[i] += 1
    return whole


def build_day_schedule(plan, env):
    count = plan['request']['days']
    first = date.fromisoformat(plan['request']['start_date'])
    base = plan['destination'] + ' sightseeing base'
    indices = {place['id']: i for i, place in enumerate(env.places, 1)}
    nights = plan['nights']
    hotel_weights = [int(i < nights) for i in range(count)]
    hotel_weights[-1] += max(0, nights - count)
    travel_weights = [int(i == 0) + int(i == count - 1) for i in range(count)]
    days = []
    local_weights = []
    visits = plan['visits']
    flexible_options = [
        ('Try a regional breakfast', 'regional breakfast'),
        ('Browse a local craft market', 'handicraft markets'),
        ('Look for a local cultural performance', 'cultural events'),
        ('Find a regional cooking class', 'cooking classes'),
        ('Explore a local art gallery', 'art galleries'),
        ('Try a regional dessert', 'local dessert shops'),
    ]
    flexible_day = 0
    candidate_count = plan.get('candidate_count', len(env.places))
    if plan['initial_base_exceeds_budget']:
        free_day_reason = 'Base expenses already exceed the group budget.'
    elif not candidate_count:
        free_day_reason = 'No available attractions matched this destination or selection.'
    elif len(visits) == candidate_count:
        free_day_reason = 'Your scheduled attractions are spread across the other days.'
    elif plan.get('budget_mode') == 'estimate' or plan.get('budget_gap', 0) > 0:
        free_day_reason = 'No additional stop fit the route and sightseeing hours for this day.'
    else:
        free_day_reason = 'No additional stop fit the route, sightseeing hours, and group budget for this day.'

    for offset in range(count):
        day = offset + 1
        stops = [v for v in visits if v['day'] == day]
        rows = []
        reminders = []
        previous, departure, previous_index = base, 9 * 60, 0
        for stop in stops:
            stop_index = indices[stop['id']]
            stop['incoming_transport'] = float(env.fare(previous_index, stop_index))
            stop['estimated_admission'] = max(0.0, float(stop['estimated_cost']) - stop['incoming_transport'])
            previous_index = stop_index
            travel = float(stop['travel_minutes'])
            if travel > 0:
                rows.append(dict(kind='travel', start=departure, end=departure + travel,
                                 label=f'Travel from {previous} to {stop["name"]}'))
            if stop['arrival'] - departure - travel >= 1:
                rows.append(dict(kind='wait', start=departure + travel, end=stop['arrival'],
                                 label=f'Wait before visiting {stop["name"]}'))
            rows.append(dict(kind='visit', start=stop['arrival'], end=stop['finish'],
                             label=stop['name'], visit_id=stop['id']))
            previous, departure = stop['name'], stop['finish']
        local_cost = sum(stop['estimated_cost'] for stop in stops)
        if stops:
            last = indices[stops[-1]['id']]
            return_minutes = float(env.minutes[last, 0])
            local_cost += env.fare(last, 0)
            if return_minutes > 0:
                rows.append(dict(kind='travel', start=departure, end=departure + return_minutes,
                                 label='Return to the sightseeing base'))
        if offset == 0:
            reminders.append('Allow time to reach the destination before the first visit.')
            if nights:
                reminders.append('Confirm your accommodation check-in time.')
        if plan['breakdown']['food'] > 0:
            reminders.append('Choose meal breaks and adjust sightseeing hours if you need more time.')
        if day == count:
            if nights:
                reminders.append('Confirm your accommodation checkout time.')
            reminders.append('Allow time for the return journey after sightseeing.')
        days.append(dict(day=day, date=(first+timedelta(days=offset)).isoformat(),
                         schedule=rows, reminders=reminders, costs={}))
        if not stops:
            days[-1]['free_day_reason'] = free_day_reason
            days[-1]['flexible_ideas'] = [
                {'label': label, 'search': f'{query} in {plan["destination"]}'}
                for label, query in (flexible_options[(flexible_day * 2 + index) % len(flexible_options)]
                                     for index in range(2))
            ]
            flexible_day += 1
        local_weights.append(Decimal(str(local_cost)))

    costs = plan['breakdown']
    keys = list(costs)
    total = int(Decimal(str(plan['estimated_total'])) * 100)
    category_shares = _split_paise(total, [Decimal(str(max(0, costs[k]))) for k in keys])
    weights = {'hotel_stay': hotel_weights, 'intercity_return_travel': travel_weights,
               'attractions_and_local_transport': local_weights}
    for key, paise in zip(keys, category_shares):
        for day, share in zip(days, _split_paise(paise, weights.get(key, [1] * count))):
            day['costs'][key] = share

    for day in days:
        day['estimated_total'] = sum(day['costs'].values()) / 100
        day['costs'] = {name: paise / 100 for name, paise in day['costs'].items()}
    return days
