"""Evaluate additional route baselines and greedy score ablations for the paper."""
from copy import copy
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from datasets import load_split
from environment import CATEGORIES, END_DAY, run_plan
from evaluate_optimization import measures
from train import factory


def decision_terms(env, j):
    place = env.places[j]
    _, _, cost, _ = env.estimate(j)
    preference = 2 * env.profile[CATEGORIES.index(place['category'])]
    cost_penalty = -0.35 * cost / env.req.budget
    travel_penalty = -0.25 * env.minutes[env.current, j + 1] / (env.req.hours * 60)
    return preference, cost_penalty, travel_penalty


def choose(env, j, method):
    preference, cost, travel = decision_terms(env, j)
    if method == 'Cheapest leg':
        return cost
    if method == 'Shortest visit':
        return -env.places[j]['duration']
    if method == 'Earliest finish':
        return -env.estimate(j)[1]
    if method == 'Preference only':
        return preference
    if method == 'Two-visit lookahead':
        successor = copy(env)
        successor.used = env.used.copy()
        successor.visits = env.visits.copy()
        successor.trajectory = env.trajectory.copy()
        successor.seen_categories = env.seen_categories.copy()
        _, reward, _ = successor.step(int(j))
        candidates = np.flatnonzero(successor.mask()[:END_DAY])
        future_score = max((sum(decision_terms(successor, k)) for k in candidates), default=0.0)
        return reward + max(future_score, 0.0)
    if method == 'Greedy without preference':
        return cost + travel
    if method == 'Greedy without cost':
        return preference + travel
    if method == 'Greedy without travel':
        return preference + cost
    raise ValueError(f'Unknown method {method}')


def plan(env, method):
    while not env.done:
        candidates = np.flatnonzero(env.mask()[:END_DAY])
        action = max(candidates, key=lambda j: choose(env, j, method)) if len(candidates) else END_DAY
        env.step(int(action))
    return env.result()


def main():
    root = Path('outputs')
    original = pd.read_csv(root / 'optimization_benchmark' / 'cases.csv')
    make = factory(load_split('test'))
    exact = original[original['method'] == 'Exact'].set_index('case')['reward']
    greedy = original[original['method'] == 'Greedy'].set_index('case')['reward']
    methods = ('Cheapest leg', 'Shortest visit', 'Earliest finish', 'Preference only', 'Two-visit lookahead',
               'Greedy without preference', 'Greedy without cost', 'Greedy without travel')
    rows = []
    for case, optimum in exact.items():
        # Confirm that the saved benchmark still corresponds to these requests.
        np.testing.assert_allclose(run_plan(make(case))['reward'], greedy.at[case], atol=1e-9)
        for method in methods:
            env = make(case)
            start = perf_counter()
            result = plan(env, method)
            elapsed = (perf_counter() - start) * 1000
            gap = optimum - result['reward']
            assert gap >= -1e-8, (method, case, gap)
            metrics = measures(env, result)
            assert not metrics['budget_violation'] or np.isnan(metrics['budget_violation'])
            rows.append(dict(method=method, case=case, latency_ms=elapsed,
                             reward_gap=max(0, gap), **metrics))
    results = pd.concat([original, pd.DataFrame(rows)], ignore_index=True)
    out = root / 'paper_extension'
    out.mkdir(exist_ok=True)
    results.to_csv(out / 'cases.csv', index=False)
    means = results.drop(columns='case').groupby('method').mean()
    means.to_csv(out / 'summary.csv')
    print(means[['reward', 'reward_gap', 'visits', 'distance_km', 'plan_found']].round(4).to_string())


if __name__ == '__main__':
    main()
