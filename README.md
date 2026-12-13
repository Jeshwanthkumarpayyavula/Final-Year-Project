# Final-year-project

# RL-Trip Planner

**[Open the live Fieldtrip demo](https://fieldtrip-planner.onrender.com/)**

Select **Try a sample trip** to generate an itinerary without signing in. The first visit may take a moment if the free service is waking up.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https%3A%2F%2Fgithub.com%2FJeshwanthkumarpayyavula%2FFinal-Year-Project)

## Public demo hosting

The button deploys the Flask app as a free Docker web service on Render. Review the service before deploying and keep the instance plan set to Free. Render supplies the public HTTPS address once the build succeeds. The free instance sleeps after 15 minutes without requests, so the next visit may take longer.

The demo includes the trained checkpoint, curated attractions, automatic trip estimates, itinerary maps, and browser-based expense splitting. It does not save profiles or accept training, feedback, or paid AI explanation requests. The **Try a sample trip** button works without a provider account. Live places are subject to map-provider availability and usage limits. If you add your own Geoapify key for live discovery, set `GEOAPIFY_API_KEY` in the Render dashboard as a secret. Keep local `.env` and trip records out of Git.

### An Adaptive Personalized Trip Planning Framework Using Reinforcement Learning and Generative AI

## Project Overview

RL-Trip Planner is an AI-powered travel planning framework designed to generate personalized travel itineraries based on user preferences, budget, travel duration and destination requirements. The framework combines Reinforcement Learning and Generative AI to support intelligent decision-making and adaptive travel planning.

## Problem Statement

Traditional travel planning requires significant manual effort to identify tourist attractions, estimate expenses and organize travel schedules. Existing travel planning systems often provide fixed recommendations with limited personalization and adaptability.

## Proposed Solution

The proposed framework integrates Reinforcement Learning for itinerary optimization and Generative AI for personalized travel plan generation. It aims to improve travel planning efficiency while considering individual preferences and budget constraints.

## Key Features

- Personalized travel recommendations
- Budget-based trip planning
- Intelligent itinerary generation
- Reinforcement Learning-based optimization
- Generative AI integration
- Destination and attraction recommendations
- Adaptive travel planning
- Travel cost estimation

## System Architecture

User Input → Data Preprocessing → Reinforcement Learning Optimization → Generative AI → Personalized Itinerary

<img width="663" height="425" alt="image" src="https://github.com/user-attachments/assets/5c35d344-11e4-4a8e-a8d3-722c13c655df" />


## Output
<img width="617" height="375" alt="image" src="https://github.com/user-attachments/assets/b4efba25-e9bd-4c58-a189-1163aa1f6cd8" />


The Fieldtrip home page provides a form for entering the starting location, destination, travel date, number of days, and traveller count. The screenshot shows a five-day trip from Chennai to New Delhi for two travellers. The current app estimates the trip cost automatically and no longer asks for a group budget target. The map beside the form displays the generated sightseeing route.


<img width="380" height="777" alt="image" src="https://github.com/user-attachments/assets/0959075f-8fc4-4fd7-9e9e-2437c9f73a78" />


The attraction selection panel lets users choose places they want the planner to consider. The example shows 52 attractions available for Delhi, with 14 selected at the time of capture. The planner accepts up to 16 manual selections. The user has chosen nature and heritage as interests and enabled the option to include amusement parks and major malls.


<img width="250" height="317" alt="image" src="https://github.com/user-attachments/assets/bb735dad-f14c-451f-b220-b4f93f0f901c" />

The All days map shows the scheduled sightseeing stops across New Delhi. Coloured markers distinguish the daily routes, and the numbers indicate the order of visits within each route. The dashed lines show approximate connections between stops, helping users understand how the itinerary is distributed across the city.

<img width="815" height="473" alt="image" src="https://github.com/user-attachments/assets/af111401-17ec-43cd-8c8c-621cc55279ef" />


The cost breakdown groups the estimate into return travel, accommodation, meals, admission and local transport, shopping, taxes and extras, and contingency. Return travel is the largest cost in this example, estimated at approximately ₹28,093 for the group. The budget tracker also lets the user enter an extra expense and see how it changes the revised total. The extra expense is ₹0 in this screenshot, so the revised estimate remains ₹51,035.44.


<img width="811" height="787" alt="image" src="https://github.com/user-attachments/assets/252e1c24-da74-4fd4-8dbf-58f6e27fb788" />


The day-by-day itinerary displays a credited photograph of India Gate above the schedule. The first day’s table shows the planned times for travel and sightseeing, including visits to the Parliament Museum, Rashtrapati Bhavan, and Gurudwara Bangla Sahib. Each scheduled attraction provides a Google Maps link and a Skip and replan option. The screen also indicates that unavailable ticket prices are excluded from the cost estimate.


<img width="856" height="677" alt="image" src="https://github.com/user-attachments/assets/67a2a6d4-4768-403e-b7fa-c27c310b975a" />


The expense splitter uses the amounts actually paid by each traveller. In this example, one traveller paid ₹16,174 and the other paid ₹30,000, giving a total of ₹46,174. Each traveller’s equal share is ₹23,087. The app calculates a single transfer of ₹6,913 from the traveller who paid less to the traveller who paid more.


## RESULT

<img width="853" height="598" alt="image" src="https://github.com/user-attachments/assets/b36d94ab-0330-42a0-8279-daa2e3e985f6" />

## ARTICLE PUBLISHED/REFERENCES:
[1] D. Gavalas, C. Konstantopoulos, K. Mastakas, and G. Pantziou, “Mobile recommender systems in tourism,” Journal of Network and Computer Applications, vol. 39, pp. 319–333, 2014.

[2] V. Mnih et al., “Human-level control through deep reinforcement learning,” Nature, vol. 518, pp. 529–533, 2015.

[3] J. Schulman, F. Wolski, P. Dhariwal, A. Radford, and O. Klimov, “Proximal policy optimization algorithms,” arXiv preprint arXiv:1707.06347, 2017.

[4] K. H. Lim, J. Chan, S. Karunasekera, and C. Leckie, “Tour recommendation and trip planning using location-based social media: A survey,” Knowledge and Information Systems, vol. 60, pp. 1247–1275, 2019.

[5] P. Lewis et al., “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in Advances in Neural Information Processing Systems, vol. 33, pp. 9459–9474, 2020.

[6] L. Chen, G. Zhu, W. Liang, and Y. Wang, “Multi-objective reinforcement learning approach for trip recommendation,” Expert Systems with Applications, vol. 226, Art. no. 120145, 2023. doi: 10.1016/j.eswa.2023.120145.

[7] J. Xie et al., “TravelPlanner: A benchmark for real-world planning with language agents,” in Proceedings of the 41st International Conference on Machine Learning (ICML), vol. 235, pp. 54590–54613, 2024.

[8] R. Albayouk, Z. Al Aghbari, and I. Afyouni, “A multi-agent reinforcement learning framework for personalized travel sequence recommendations,” Knowledge-Based Systems, vol. 347, Art. no. 116319, 2026. doi: 10.1016/j.knosys.2026.116319.

[9] R. S. Sutton and A. G. Barto, Reinforcement Learning: An Introduction, 2nd ed., Cambridge, MA, USA: MIT Press, 2018.

[10] C. Szepesvári, Algorithms for Reinforcement Learning, Morgan & Claypool Publishers, 2010.

[11] A. Vaswani et al., “Attention is all you need,” in Advances in Neural Information Processing Systems, vol. 30, 2017.

[12] T. Brown et al., “Language models are few-shot learners,” in Advances in Neural Information Processing Systems, vol. 33, pp. 1877–1901, 2020.

[13] S. Yao et al., “ReAct: Synergizing reasoning and acting in language models,” in International Conference on Learning Representations (ICLR), 2023.

[14] V. Karpukhin et al., “Dense passage retrieval for open-domain question answering,” in Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing (EMNLP), pp. 6769–6781, 2020.

[15] H. Van Hasselt, A. Guez, and D. Silver, “Deep reinforcement learning with double Q-learning,” in Proceedings of the AAAI Conference on Artificial Intelligence, vol. 30, no. 1, 2016.

[16] Z. Wang, T. Schaul, M. Hessel, H. Van Hasselt, M. Lanctot, and N. De Freitas, “Dueling network architectures for deep reinforcement learning,” in Proceedings of the 33rd International Conference on Machine Learning (ICML), vol. 48, pp. 1995–2003, 2016.

[17] T. Schaul, J. Quan, I. Antonoglou, and D. Silver, “Prioritized experience replay,” in International Conference on Learning Representations (ICLR), 2016.

[18] D. Silver et al., “Mastering the game of Go with deep neural networks and tree search,” Nature, vol. 529, pp. 484–489, 2016.

[19] D. Vansteenwegen, W. Souffriau, and D. Van Oudheusden, “The orienteering problem: A survey,” European Journal of Operational Research, vol. 209, no. 1, pp. 1–10, 2011.

[20] G. Laporte and S. Martello, “The selective travelling salesman problem,” Discrete Applied Mathematics, vol. 26, nos. 2–3, pp. 193–207, 1990.

[21] D. Gavalas, C. Konstantopoulos, K. Mastakas, and G. Pantziou, “A survey on algorithmic approaches for solving tourist trip design problems,” Journal of Heuristics, vol. 20, pp. 291–328, 2014.

[22] M. Orabi, I. Afyouni, and Z. Al Aghbari, “TourPIE: Empowering tourists with multi-criteria event-driven personalized travel sequences,” Information Processing & Management, vol. 62, no. 2, Art. no. 103970, 2025. doi: 10.1016/j.ipm.2024.103970.

[23] F. Ricci, L. Rokach, and B. Shapira, Eds., Recommender Systems Handbook, 3rd ed., Springer, 2022.

[24] D. P. Kingma and J. Ba, “Adam: A method for stochastic optimization,” in International Conference on Learning Representations (ICLR), 2015.

[25] A. Raffin, A. Hill, A. Gleave, A. Kanervisto, M. Ernestus, and N. Dormann, “Stable-Baselines3: Reliable reinforcement learning implementations,” Journal of Machine Learning Research, vol. 22, no. 268, pp. 1–8, 2021.








