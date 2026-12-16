"""Spread a deterministic itinerary over more days while retaining its stops."""
from environment import END_DAY


def spread_visits(make_env, plan, *, balance=False):
    """Find the most feasible days for the selected stop order using daily route costs."""
    visits = plan['visits']
    occupied = len({visit['day'] for visit in visits})
    target = min(plan['request']['days'], len(visits))
    if plan.get('stochastic') or not visits or (occupied >= target and not balance):
        return plan

    env = make_env()
    indices = {place['id']: i for i, place in enumerate(env.places)}
    actions = [indices[visit['id']] for visit in visits]
    available = env.req.budget - env.initial

    # A segment is one day's route from and back to the sightseeing base.
    segments = [[] for _ in actions]
    for start in range(len(actions)):
        env.clock, env.current, env.spent = 9 * 60, 0, env.initial
        for end in range(start, len(actions)):
            action = actions[end]
            _, finish, cost, valid = env.estimate(action)
            if not valid:
                break
            env.clock, env.current = finish, action + 1
            env.spent += cost
            segments[start].append((end + 1, env.spent - env.initial + env.fare(env.current, 0)))

    # Estimates without a budget cap can prioritize an even number of visits.
    # Capped plans need the cheapest feasible partition.
    previous = {0: (0.0, 0, ())}
    best = ()
    for day in range(1, target + 1):
        current = {}
        for start, (cost, imbalance, ends) in previous.items():
            if start == len(actions):
                continue
            for end, daily in segments[start]:
                candidate = (cost + daily, imbalance + (end - start) ** 2, (*ends, end))
                incumbent = current.get(end)
                better = incumbent is None or (candidate[:2][::-1] < incumbent[:2][::-1] if balance else candidate < incumbent)
                if candidate[0] <= available + 1e-8 and better:
                    current[end] = candidate
        if (day > occupied or (balance and day == occupied)) and len(actions) in current:
            best = current[len(actions)][2]
        previous = current
    if not best:
        return plan

    replay = make_env()
    start = 0
    for end in best:
        for action in actions[start:end]:
            if not replay.mask()[action]:
                return plan
            replay.step(action)
        replay.step(END_DAY)
        start = end
    while not replay.done:
        replay.step(END_DAY)
    return {**plan, **replay.result(), 'pacing_applied': True}
