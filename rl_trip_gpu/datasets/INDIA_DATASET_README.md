# Imported India attraction dataset
User supplied Top Indian Places to Visit.csv, copied without changes as india_places_source.csv.
325 raw records / 214 city labels. No coordinates, price dates, licence information or traveller feedback labels supplied.
Adapter validates fees/durations, deduplicates city/name, maps categories and geocodes named attractions for planning. Public redistribution rights should be checked before publishing the source dataset.
Existing curated destinations take precedence. Other exact city matches use the CSV before generic discovery. Offline mode retains offline demos.
Training: python train_india.py. Seed 2026, 1000 episodes; city-disjoint 70/15/15 split, original PPO and greedy baselines. Geometry is simulated, never used by live planner. Results do not establish real-route performance. The new checkpoint is experimental and does not replace production weights.
