# CricEngine AI — Training Workspace (`GRU + GATCN`)

This folder contains all training prototypes, multi-format team selection pipelines, trained checkpoints, benchmark evaluations, visualizations, interactive explorer dashboard, and technical reports for the **GRU + GATCN + MILP** track.

## Structure
- `train.py`, `evaluate.py`, `src/`, `checkpoints/`, `results/` — Initial standalone prototype files
- `experiments/01_prototype_ipl/` — Experiment 1: IPL 20-player graph prototype (`10` epochs)
- `experiments/02_india_playing_xi_optimizer/` — Experiment 2: Multi-format GRU + GATCN + SciPy MILP Playing XI prototype
- `experiments/03_full_scale_training/` — Experiment 3: Full-scale training (`<2023` train, `2023` val, `2024–2026` test; `92,979` params, Best Epoch `21`, Best Val Loss `3.0822`)
- `experiments/04_india_winloss_availability_optimizer/` — Experiment 4: India Win/Loss stratification & point-in-time availability/squad benchmark across `130` India matches (`2024–2026`) with **15-player Touring Squads** (`Settings A & C`) & **11-player Playing XI** (`Setting B`), including `CRICENGINE_AI_TECHNICAL_REPORT.pdf`
- `experiments/05_scaled_bipartite_gru_gatcn/` — Experiment 5: Scaled (`259,811` params) **True Bipartite Opponent-Only GRU + GATCN** (`Team A <-> Team B`, unclipped linear output heads, directly supervised `rating_head`, `<2023` scaler only; Best Epoch `18`, Best Val Loss `2.4987`, overall Runs MAE `12.09`, `±10r` tolerance accuracy `59.1%`, `±0.5w` `63.4%`), plus `EXPERIMENT_REPORT.md`
- `experiments/06_cricengine_v6/` — Experiment 6: Full 14-table audit & reconciliation, zero-leakage `data_v6` feature store (`42` sequence cols with fixed format-accurate over phases, `41` pre-match context/Bayesian `r_bat/r_bowl/r_field` ranking cols, `508,854` strict `ASOF` H2H graph edges, `player_age_at_match` excluded), controlled ablations, Huber loss, 4 rolling-origin validation folds (`2019–2022`), 3-seed uncertainty ensemble (`387,023` params; untouched `2024–2026` test Runs MAE `11.63`, `±10r` `63.0%`, `NDCG@11` `0.619`, `91.2%` conformal coverage; `70.77%` Role-MILP XI overlap & `45.40%` Setting C 15-man squad overlap), plus `EXPERIMENT_6_REPORT.md` and `CRICENGINE_AI_EXP6_REPORT.pdf`
- `experiments/07_whiteball_odi_t20_v7/` — Experiment 7: Pure White-Ball (`ODI + T20` Only, `test_format_rows = 0`) reproduction of the full Experiment 6 zero-leakage workflow (`179,969` Starting-XI rows across `8,188` white-ball fixtures, `414,214` white-ball `ASOF` H2H edges across `7,047` matches), controlled ablations (`E7_0`–`E7_5c`), staged hyperparameter tuning (`T1_lr3e4_fixed`, `288,303` params), 4 rolling-origin validation folds (`2019–2022`), and 3-seed ensemble (`2024–2026` test overall Runs MAE `10.71`, T20 `9.93`, `±10r` `65.5%` / T20 `67.7%`, `NDCG@11` `0.615`, `91.41%` conformal coverage; Stage 2 across `103` India white-ball fixtures: `ODI` Role-MILP XI `83.9%`, `T20` `66.0%`, Overall `70.52% ± 16.62%`), plus `EXPERIMENT_7_REPORT.md` and `CRICENGINE_AI_EXP7_REPORT.pdf`
- `dashboard/` — 5-Tab Interactive CricEngine AI Explorer Web App (`app.py`, `static/index.html`):
  1. **Match Center**: Cricinfo-style scorecards, ball-by-ball commentary, and 16 ML features
  2. **14 Tables & Data Lake**: Interactive browser for all 14 DuckDB 3NF tables and 5 Parquet views + CSV export
  3. **Player & 5×16 Matrix Inspector**: Search players, inspect raw vs Z-scored `5 × 16` trailing match matrices
  4. **Exp 4 Predictions Explorer**: Match-by-match actual vs MILP-predicted 15-man Squads / 11-man XIs across 130 India matches
  5. **Live Team Selector (MILP)**: Real-time Stage 2 MILP optimizer powered by **Exp 5 Scaled Bipartite GRU + GATCN** under BCCI constraints (`11-player XI` or `15-player Squad`)

## Running from Inside the Repository
The experiment and dashboard `Config` files expect `data/` to resolve to the repository's curated data lake (`repo/data/datalake`). From inside `TRAINING/GRU + GATCN/`, create a local symlink before running scripts:
```bash
ln -s ../../data/datalake data
```

To launch the Interactive Explorer Dashboard:
```bash
PORT=8505 python dashboard/app.py
```
