# RL-Trip Planner: An Adaptive Personalized Trip Planning Framework Using Reinforcement Learning and Generative AI

A runnable educational project: PyTorch masked PPO + a constrained greedy fallback + optional grounded generative explanation. Use Colab for GPU training and VS Code for a local browser interface. A CPU-trained checkpoint, visible synthetic datasets, and measured results are included, so offline planning works immediately.

## Start here: do not run every .py file

Extract the ZIP. In VS Code choose **File → Open Folder → rl_trip_gpu** (the folder containing `server.py`). Use Python 3.11 or 3.12. Open **Terminal → New Terminal**.

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py
```

No environment activation is required with these commands. If Windows does not recognise `python`, install Python and enable its PATH option; alternatively use `py -3.12 -m venv .venv` for the first command.

**macOS / Linux:**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py
```

Open **http://127.0.0.1:5000** in your browser. Keep the terminal running. Press Ctrl+C in the terminal to stop. The address works on the computer running the server; it is not a publicly hosted website.

Only `server.py` starts the website. It imports the other Python modules automatically. HTML/CSS/JavaScript inside `templates/` and `static/` create the interface; do not run them as Python. Keep the folders together. If port 5000 is occupied, change the last line of server.py and use the matching port in the browser.

## Recommended combined Colab + VS Code workflow

1. Upload `RL_Trip_Planner_GPU_Colab.ipynb` to https://colab.research.google.com/ .
2. Choose **Runtime → Change runtime type → GPU** if available. The device check must report CUDA for GPU execution. Allocation is controlled by Colab.
3. Run the numbered notebook cells in order. Every source file is created inside the notebook; no ZIP upload is necessary. Dependencies, API secrets, scenario generation, training, testing, plots, sample planning and feedback are explained before their code.
4. The last cells launch the same Flask interface inside a Colab output frame and export a ZIP. Download the ZIP before the runtime resets: temporary Colab files and feedback will otherwise be lost.
5. Extract that ZIP in VS Code and follow the commands above. GPU-trained weights load on CPU too. You do not need to retrain locally.

Colab iframe geolocation may be restricted by the browser. Enter your origin city instead. GPU training and local browser use are independent: CUDA is optional for inference. Small networks can be slower on a GPU because transferring tiny batches has overhead.

## What the interface collects and computes

A profile nickname, origin city or explicitly requested GPS coordinates, destination, dates, days, travellers, sightseeing hours, interests, travel mode, return fare, hotel room estimate, rooms, nights, food allocation, shopping and miscellaneous expenses. Total budget means **the whole group**. No account, email or identity is necessary.

| Expense | Calculation |
|---|---|
| Return travel | Return fare per traveller × travellers; use your quote or an explicitly labelled distance approximation |
| Hotels | Room price per night × rooms × nights |
| Food | Food per person per day × people × days × learned cost correction |
| Shopping | Entered group allocation |
| Taxes, tips, parking, tolls, insurance, etc. | Entered group miscellaneous allocation; include anything important to your trip here |
| Attractions + local transport | Selected admissions and route fares, including daily return to destination centre, with cost correction |
| Contingency | 10% of total group budget |

The planner stops scheduling visits when a next attraction plus the return leg cannot fit the remaining estimated money or daily sightseeing time. If base expenses exceed budget, the page explicitly reports that and schedules no attractions. It does not silently produce a valid-looking over-budget trip. Shopping and extras set to zero mean no allocation for them.

**Hotel prices are supplied by you, not a booking API.** Optional live hotel discovery lists mapped hotel names and map links; it cannot confirm prices or availability. A hotel is not claimed to be within budget until you check its total rate and enter it. Hotel routing currently starts at the destination centre, not at a confirmed hotel. Travel to/from the destination is costed but not inserted into daily attraction time windows. Adjust first/last-day sightseeing hours to allow travel; departure schedules, meal breaks, closed weekdays, visas, and international currency conversion are not implemented. The current tariff assumptions are for domestic India. “Complete budget” means all these explicit allocations, not a guarantee of every possible real-world charge.

Try the offline default Chennai → Mysuru, ₹10,000, 2 days, 1 person, 1 room, 1 night. Then change budget or shopping to see the constraints work. Six offline cities are included: Chennai, Mysuru, Jaipur, Delhi, Agra and Hyderabad. Live mode resolves other locations with Nominatim and discovers mapped attractions within 15 km; it is not a complete inventory of all famous places. At most 16 candidates are considered.

## GPU model, training and testing

`torch_agents.py` moves actor, critic and training tensors to CUDA only when `torch.cuda.is_available()` is true, otherwise CPU. To enable local NVIDIA GPU training, use the official installer selector at https://pytorch.org/get-started/locally/ for your OS/driver; installing an arbitrary CUDA wheel is not sufficient on a computer without a compatible GPU. Check:

```bash
python -c "import torch; print(torch.cuda.is_available()); print(torch.__version__)"
```

From your project virtual environment:

```bash
python train.py --episodes 1000
python train.py --test-only
python -m unittest -v test_project
python plots.py
```

Use the virtual environment's Python path from the installation commands, or activate it first. The interface also has a training button; terminal output reports validation every 100 episodes. Training replaces the base checkpoint and test report. Avoid editing/training while concurrent users are using this educational server.

| File | Purpose | Scenarios |
|---|---|---:|
| datasets/train.csv / train.json | Request scenarios used for PPO rollouts and gradient updates | 160 |
| datasets/validation.csv / validation.json | Checkpoint selection; never used as training trajectories | 40 |
| datasets/test.csv / test.json | Final evaluation of Greedy, PPO and Hybrid | 60 |
| datasets/pois.csv / pois.json | Six illustrative Chennai attraction records for the simulator | 6 |

RL does not train against a correct itinerary label. It interacts with `TripEnv`, selecting attractions or END_DAY; it receives reward for matching interests and diversity, with cost/travel penalties. Hard masks enforce calculated time and cost limits. PPO uses an actor/critic, masked categorical actions, GAE, clipped policy updates and entropy regularisation. Validation chooses `models/ppo_best.pt`. Test outputs `outputs/test_predictions.csv` and `test_metrics.csv`.

**Data limitations:** these sets are generated synthetic request scenarios, with separate scenario IDs and independently seeded sampling. Small discrete configurations can overlap. They are not separate real travellers or held-out cities; training on Chennai does not establish generalisation to India. There is no real booking/traveller dataset supplied. Increase quality by collecting consented trip records and dated verified prices, training across more cities, then holding out users/cities and evaluating several random seeds. Do not repeatedly tune on this test set and call the resulting metrics independent evidence.

Bundled run: 1,000 training episodes on **CPU**, not GPU. Mean test reward: Greedy ~4.822, PPO ~3.949, Hybrid ~4.823. Estimated budget violation rate was 0% on base-feasible requests; a nonempty feasible plan was found in ~93.3% of all requests. PPO alone underperforms greedy here. Hybrid chooses whichever plan has higher *estimated simulator utility*. This is not evidence of higher actual satisfaction. Reward is not accuracy, precision/recall, ROC or a real user study. Full figures and actual timing/device metadata are included in outputs/. Your GPU retraining may produce different results.

## Feedback: what really learns

Enable local saving, take a trip, then enter **actual group spending excluding unused reserve**, an overall 1–5 rating, and category ratings. The planner persists preference weights and a conservative 1–3× correction for uncertain food/admission/local transport costs; it recalculates the itinerary. Return travel and hotel values remain supplied/estimated base amounts, so correct them manually when quotes change.

A true PPO gradient update is only attempted when **Sample PPO actions** was enabled and the matching checkpoint still exists. A deterministic greedy or argmax plan is not an on-policy PPO trajectory. The terminal feedback reward penalises overspending. A simulator validation gate rolls back an update if validation reward decreases; the interface reports accepted, rejected or not attempted. Passing that small validation gate does not guarantee improved real-user outcomes. Per-profile PPO checkpoints are saved separately so one traveller's feedback does not overwrite everyone else's model. Preference/cost adaptation still works for deterministic plans.

Optional local persistence writes coordinates/preferences/trips/feedback under `user_data/` and private checkpoints under models/. Use a nickname, not a password. Delete the matching profile JSON and private checkpoint to reset it. Do not commit these files, .env or API keys. This is a local prototype without authenticated user accounts; do not expose it publicly without authentication, access isolation, HTTPS, quotas, consent and retention controls.

## API setup: start without any keys

Copy `.env.example` to `.env` in the project folder and fill only the keys you need. On Windows use `Copy-Item .env.example .env`, on Linux/macOS `cp .env.example .env`. Restart the server after changes. Colab uses the Secrets panel instead; notebook code loads those secrets into environment variables.

| Provider | Included use | Key / limits |
|---|---|---|
| Nominatim | Resolve origin/destination | No key; public service requires appropriate User-Agent, caching, ≤1 request/second and OSM attribution. Set OSM_USER_AGENT with your contact for live use. Prototype caches and rate-limits geocoding. Use a paid/self-hosted provider for scale. |
| Overpass / OpenStreetMap | Attraction discovery; optional hotel names | No key. Shared servers can time out and coverage is incomplete. Hotel rates are not provided. |
| OpenRouteService | Optional road distance/duration matrix | ORS_API_KEY; account quota applies. Public transport remains an estimate, not a transit schedule API. Geometric fallback is visible. |
| OpenAI Responses API | Grounded explanation after clicking GenAI | OPENAI_API_KEY and accessible OPENAI_MODEL; API billing/access is separate from ChatGPT. Sends plan/preferences and retrieved text, including budget/destination; does not send precise origin GPS. Core budgeting stays outside the language model. |
| MediaWiki | Descriptions for the optional generative explanation | No key; descriptions can be missing. Instructions inside retrieved content are treated as untrusted. |
| Open-Meteo | Weather helper in api.py / notebook | No key for supported noncommercial forecast use; near-future dates only. Not used to automatically replan routes. |

Official setup/reference links: https://operations.osmfoundation.org/policies/nominatim/ · https://dev.overpass-api.de/overpass-doc/en/ · https://openrouteservice.org/dev/ · https://platform.openai.com/docs/api-reference/responses · https://open-meteo.com/en/docs · https://github.com/googlecolab/colabtools/blob/main/google/colab/output/_util.py . API costs and service limits can change; consult each provider before large experiments.

All offline flows and mocked HTTP flows were tested here. OpenAI/ORS authenticated calls and CUDA execution were not tested without keys/GPU. Browser appearance and Colab proxy behaviour depend on your runtime; manual origin entry is the reliable fallback to iframe GPS.

## Module guide

- server.py: Flask website and JSON endpoints; run this for the UI.
- environment.py: trip state, cost accounting, action masks, simulator and hybrid planner.
- torch_agents.py: neural PPO and CUDA/CPU checkpoint handling.
- datasets.py: writes visible synthetic train/validation/test scenarios.
- train.py: train, select validation checkpoint and final test report.
- budget.py: origin resolution and round-trip estimates.
- api.py: provider adapters and grounded generation.
- demo_data.py: offline India attractions, with illustrative costs.
- feedback.py: saved preferences, actual cost correction, guarded policy update.
- plots.py: architecture and measured experiment figures.
- test_project.py: automated behaviour checks.
- templates/index.html + static/: browser interface.

This is a runnable research prototype, not a verified booking engine or evidence for the placeholder accuracy/user-study claims in an IEEE draft. Use measured results from your actual runs in your paper.


## Automatic group cost estimation
The browser now estimates the group total without a total-budget input. Room, meal and fare defaults remain editable estimates, not live quotes. It schedules time-feasible visits using a conservative internal cost ceiling, totals actual scheduled costs, then adds 10% contingency. The output shows total and per-traveller estimates. Existing API requests supplying a budget retain budget-limit behavior for experiments.

Destination data defaults to Automatic: six demo cities use offline records, other destinations use live geocoding and OSM discovery. Choose Live to refresh even a demo city. Internet is required; ORS and OpenAI keys are not required for destination discovery. Configure OSM_USER_AGENT with your contact in .env for public geocoding. A provider failure is shown explicitly. Prices and opening hours remain estimates; coverage is limited to up to 16 candidates within the discovery radius.
