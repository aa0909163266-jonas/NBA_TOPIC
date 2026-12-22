# NBA_TOPIC

An independent sports analytics pipeline using public NBA play-by-play and shot-chart data (`nba_api`) to model **Expected Shot Value (ESV)** under the observed assist-to-shot network via canonical absorbing Markov chains, paired with separate **PageRank** network centrality analysis and constrained exact enumeration for model-recommended lineups.

## Final Whitepaper (English)
- [NBA_Tactical_Offense_Whitepaper_EN.pdf](01_Final_Deliverables/NBA_Tactical_Offense_Whitepaper_EN.pdf) (6-page A4 academic whitepaper, recommended for browser viewing)
- [NBA_Tactical_Offense_Whitepaper_EN.docx](01_Final_Deliverables/NBA_Tactical_Offense_Whitepaper_EN.docx) (Microsoft Word source)

## Core Modules
- `0_main_launcher.py` — Unified CLI launcher for the full 3-team (Nuggets, Warriors, Celtics) pipeline.
- `1_data_pipeline.py` — Public NBA API ingestion (`PlayByPlayV3`, `ShotChartDetail`, `TeamDashLineups`), 14-zone polar spatial discretization, and composite-key `(Game_ID, Event_Num)` assist-to-shot joining.
- `2_epv_model.py` — 14-zone EV estimation with 2,000-resample game-clustered bootstrap 95% CIs, canonical absorbing Markov chain `P = [Q B; 0 I]` (`ρ(Q) < 1` numerically verified), closed-form ESV `v = (I - Q)⁻¹ B g`, and playing-time normalized Per-36-Min pairwise synergy rates.
- `3_tests.py` — 60/22-game out-of-sample validation (`MAE` / `RMSE` with 5,000-resample paired bootstrap 95% CIs) and observational assist-scoring correlation tests.
- `4_network_analysis.py` — Directed assist-network PageRank centrality (`α = 0.85`) and constrained exact enumeration over feasible 5-man lineups.
- `generate_markov_diagram.py` — Generates the 14-zone spatial & absorbing Markov architecture diagram (`markov_model_architecture.png`).
