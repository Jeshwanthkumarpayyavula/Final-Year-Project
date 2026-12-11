from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p = Path('rl_trip_gpu/outputs/optimization_benchmark')
if (p/'summary.csv').exists():
    df = pd.read_csv(p/'summary.csv').set_index('method')
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), layout='constrained')
    for ax, metric, label in zip(axes.flat,
        ['reward', 'budget_utilization', 'sightseeing_utilization', 'preference_fit'],
        ['Mean simulator reward', 'Budget utilization (%)', 'Sightseeing utilization (%)', 'Preference fit']):
        df[metric].plot.barh(ax=ax, color='#378575')
        ax.set(xlabel=label, ylabel='')
    fig.savefig(p/'comparison.png', dpi=300)
