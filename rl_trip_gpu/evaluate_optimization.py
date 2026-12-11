"""Evaluate saved policies under a shared itinerary objective."""
from pathlib import Path
import time
from copy import copy
import numpy as np
import pandas as pd
from environment import END_DAY, run_plan, hybrid_plan
from datasets import load_split
from train import factory
from torch_agents import PPO

def exact(make):
    """Enumerate all feasible action sequences for the six-sight benchmark."""
    env = make()
    if env.n > 6 or env.req.days > 3:
        raise ValueError('Exact enumeration is limited to six sights and three days.')
    best = None

    def visit(state):
        nonlocal best
        if state.done:
            if best is None or state.total_reward > best['reward']:
                best = state.result()
            return
        for action in np.flatnonzero(state.mask()):
            child = copy(state)
            child.used = state.used.copy()
            child.visits = state.visits.copy()
            child.trajectory = state.trajectory.copy()
            child.seen_categories = state.seen_categories.copy()
            child.step(int(action))
            visit(child)

    visit(env)
    return best

def measures(env, plan):
    visits = plan['visits']
    distance = travel = 0.0
    indices = {place['id']: i for i, place in enumerate(env.places, 1)}
    for day in range(1, env.req.days + 1):
        stops = [0] + [indices[v['id']] for v in visits if v['day'] == day] + [0]
        for start, end in zip(stops, stops[1:]):
            distance += env.km[start, end]
            travel += env.minutes[start, end]
    hours = env.req.days * env.req.hours * 60
    return dict(
        reward=plan['reward'], plan_found=int(plan['feasible']), visits=len(visits),
        preference_fit=plan['preference_fit'], diversity=plan['diversity'],
        budget_utilization=100 * plan['estimated_total'] / env.req.budget,
        sightseeing_utilization=100 * sum(v['duration'] for v in visits) / hours,
        travel_utilization=100 * travel / hours, distance_km=distance,
        budget_violation=(np.nan if plan['initial_base_exceeds_budget']
                          else int(plan['estimated_total'] > env.req.budget + .01)),
    )

def main():
    requests = load_split('test')
    make = factory(requests)
    agent = PPO.load('models/ppo_best.pt')
    np.random.seed(42)
    rows = []
    for i in range(len(requests)):
        create = lambda: make(i)
        for name, planner in [
            ('Exact', lambda: exact(create)),
            ('Random', lambda: run_plan(create(), method='random')),
            ('Nearest neighbor', lambda: run_plan(create(), method='nearest')),
            ('Greedy', lambda: run_plan(create())),
            ('PPO', lambda: run_plan(create(), agent)),
            ('Hybrid', lambda: hybrid_plan(create, agent)),
        ]:
            start = time.perf_counter()
            plan = planner()
            elapsed = 1000 * (time.perf_counter() - start)
            if name == 'Exact':
                optimum = plan['reward']
            gap = optimum - plan['reward']
            assert gap >= -1e-8, (name, i, gap)
            rows.append(dict(method=name, case=i, latency_ms=elapsed,
                             reward_gap=max(0, gap), **measures(create(), plan)))
    out = Path('outputs/optimization_benchmark')
    out.mkdir(exist_ok=True)
    results = pd.DataFrame(rows)
    results.to_csv(out / 'cases.csv', index=False)
    summary = results.drop(columns='case').groupby('method').mean()
    summary.to_csv(out / 'summary.csv')
    print(summary[['reward', 'reward_gap', 'plan_found', 'visits']].to_string())

if __name__ == '__main__':
    main()
