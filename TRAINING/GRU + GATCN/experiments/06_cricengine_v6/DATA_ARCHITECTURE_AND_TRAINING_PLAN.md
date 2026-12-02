# CricEngine AI — Experiment 6 Step 1: Complete 14-Table Audit, Data-to-Model Blueprint & Training Plan

This document defines the exact, zero-leakage data architecture and step-by-step training plan for **Experiment 6** (`GRU + GATCN`). Every number, schema, coverage rate, and Match `1478904` example below comes directly from our audit of `data/curated/cricengine.duckdb`, the external Parquet stores, and the newly built [`data_v6/`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/data_v6/data_audit_v6.json) store.

---

## 1. What We Used Before vs What We Found in the Audit

Experiments 3–5 read only **16 columns** from `feature_store_v3b/player_match` over a **5-match** cross-format window (~10% of the data lake). Our audit also uncovered **four critical data facts**:
1. **`player_age_at_match` is `92.5% NULL`** in Starting-XI rows, and Exp 3–5 replaced it with `0.0` (confusing unknown age with 0).
2. **`career_powerplay_*` and `career_death_*` in `contextual_features` are `100.0% NULL`** — they were empty schema columns that must be computed directly from the `4,383,700` rows in `fact_ball_by_ball`.
3. **`rating_store_v4/player_rating_history` (`73,039` rows)** holds the **3 separate Bayesian ranking/rating pillars** (`r_bat`, `r_bowl`, `r_field` + uncertainties `rd_bat`, `rd_bowl`, `rd_field` + `vorp_rating`), which hit **`95.14%`** (`189,992 / 199,704`) of all Starting-XI player-matches via a strict `ASOF` join (`as_of_date < start_date`).
4. **`fact_ball_by_ball` (`4,383,008` regulation deliveries after excluding `692` `SUPER_OVER` deliveries)** gives us both **phase-level splits** (`PP`, `MID`, `DEATH`) AND **`239,805` strict pre-match Batter-vs-Bowler Head-to-Head (H2H) edges** across `7,864` matches!

---

## 2. Complete Audit & Role Assignment: All 14 DuckDB Tables + 5 External Parquet Stores

### A. All 14 Tables in `cricengine.duckdb`

| # | DuckDB Table | Rows | Cols | Role in Experiment 6 (`Stage 1` vs `Stage 2` vs `Audit/Exclude`) | Exact Features / Fields Extracted |
|---:|---|---:|---:|---|---|
| 1 | `dim_match` | `9,085` | `16` | **Stage 1 Split & Context** | `match_id`, `match_format`, `start_date`, `competition_tier`, `team_1`, `team_2` (`<2023` Train, `2023` Val, `2024–2026` Test) |
| 2 | `dim_match_context` | `9,085` | `13` | **Stage 1 Context + Stage 2 Eval** | `venue_name`, `outcome_winner`, `outcome_result` (flags `197` no-result matches so incomplete games aren't penalized as losses) |
| 3 | `dim_player_master` | `7,014` | `4` | **ID Resolution (Stage 1 & 2)** | Canonical `player_id` <-> `canonical_name` |
| 4 | `fact_ball_by_ball` | `4,383,700` | `21` | **Stage 1 Sequence + GAT Edge Attrs** | Computes 12 batting/bowling phase features (`POWERPLAY`, `MIDDLE`, `DEATH`, `NEW_BALL`, `WORN_BALL`, `OLD_BALL`), `singles_pct`, `twos_threes_pct`, AND `239,805` strict pre-match H2H `(batter_id, bowler_id)` graph edges (`h2h_balls`, `h2h_runs`, `h2h_wkts`) |
| 5 | `fact_delivery_dismissal` | `136,691` | `9` | **Stage 1 Bowling & H2H Targets** | `bowler_credited` filter for phase wickets (`pp/mid/death_bowl_wkts`) & H2H dismissals |
| 6 | `fact_dismissal_fielder` | `94,926` | `6` | **Stage 1 Fielding Features** | Summarized via `player_match` (`catches_taken`, `stumpings_taken`, `runouts_involved`) |
| 7 | `fact_innings` | `19,697` | `14` | **Stage 1 Clean Filtering** | `is_super_over = FALSE` drops `692` super-over balls cleanly from regulation statistics |
| 8 | `fact_match_participation` | `200,709` | `10` | **Stage 1 XI Filter + Stage 2 Squads** | Stage 1 uses `in_starting_xi = TRUE` (`199,704` rows, `0` duplicates); Stage 2 uses full roster (`±35d`) for Series Squads |
| 9 | `fact_match_replacement` | `825` | `9` | **Stage 1 Exclusion Audit** | Concussion/Impact subs (`1,005` non-XI rows); prevents mislabeling partial subs as full Starting-XI outcomes |
| 10 | `fact_pairwise_synergy_matrix` | `0` | `7` | **Empty Placeholder (Stage 2 Dynamic)** | Empty in DB (`0` rows); computed post-training dynamically from Stage 1 embeddings + tactical pairs |
| 11 | `player_source_identity` | `7,029` | `5` | **Metadata / Audit Only** | Cricsheet external ID mapping (not a neural input) |
| 12 | `data_quality_results` | `1,160` | `8` | **Audit Only** | ETL warning log (city metadata warnings, etc.) |
| 13 | `data_source_manifest` | `5` | `13` | **Provenance Only** | Source archive hashes/counts |
| 14 | `fact_match_official` | `37,467` | `5` | **Excluded (Non-Player)** | Umpires & match referees |

### B. External Parquet Stores (`data/`)

| Store / Table | Rows | Cols | Null Caveats Observed | Role in Experiment 6 |
|---|---:|---:|---|---|
| `feature_store_v3b/player_match` | `200,709` | `51` | `player_age` `92.5%` null, `batting_hand/style` `92.5–93.2%` null | Upgraded from `16` -> **`42`** sequence features (`runs`, `balls`, `4s`, `6s`, `position`, `maidens`, `dot_pct_bowled`, `has_batted`, `has_bowled`, etc.) |
| `feature_store_v3b/rolling_match` | `602,127` | `34` | Covers `window_size ∈ {5, 10, 20}` (`3.5%` debut nulls) | Pre-match multi-horizon context (`w=10` decayed SR/Econ, `w=20` shrunk SR/Econ, batting avg, bowling SR, `days_since_last_match`) |
| `feature_store_v3b/rolling_time` | `602,127` | `19` | Covers `window_days ∈ {30, 90, 365}` | Available for calendar-window sensitivity ablations |
| `feature_store_v3b/contextual_features` + `baselines` | `200,709` | `18` | **`career_powerplay_*` & `career_death_*` are `100%` null** | Supplies `venue_historical_park_factor`, `opposition_bowling/batting_quality_index`, `is_home`, `is_neutral` + team baseline averages |
| `rating_store_v4/player_rating_history` | `73,039` | `36` | **`95.14%` strict prior hit rate**; `4.86%` debutants flagged | Supplies the **3 Ranking Pillars (`pre_r_bat`, `pre_r_bowl`, `pre_r_field`)**, uncertainties (`pre_rd_*`), `pre_vorp_rating`, `pre_r_allround`, `recent_form_*` |
| `enrichment_v3b/*` | `7,014`+ | `15` | `date_of_birth`/`batting_hand`/`style` `99.5%` null globally | Supplies `current_role` (6-class categorical embedding) + Stage 2 roster classifications |
| `predictive_store_v4c/*` | `9,708` | `27` | Coverage `2020–2026` subset only | External benchmark reference (CRPS/MAE), never leaked as inputs |

---

## 3. Exact Data Flow: What Enters at Every Point (Real Example: Match `1478904`, India vs Australia ODI, `2025-10-19`)

Instead of dumping 100 columns blindly into the GRU, Experiment 6 separates **when** each piece of information enters the model so there is zero temporal leakage and clean mathematical separation:

### Stage 1A — Historical Sequence Input `x_seq` $\in \mathbb{R}^{N \times L \times 42}$ (Enters the **GRU**)
- **What it represents:** Each of the $N=22$ players' last $L \in \{5, 10, 15, 20\}$ matches **strictly prior to `2025-10-19`**.
- **Real example — Virat Kohli (`ba607b88`):**
  His last 5 prior matches in [`player_match_v6.parquet`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/data_v6/player_match_v6.parquet) (`1473489` through `1473511`) were all IPL T20s (`62, 43, 54, 12, 43` runs at `batting_position = 1.0`, `pp_bat_runs = 29, 42, 33, 12, 13`), zero bowling (`has_bowled = 0.0`).
  - Why increasing $L$ (`10` / `15` / `20`) + adding **format-specific history** matters here: a 5-match all-format window only sees IPL T20s; an ODI-aware + longer window preserves his ODI Champions Trophy/bilateral trajectory too!
  - Explicitly distinguishes **did not bat (`has_batted_num = 0`)** vs **out for 0 (`runs = 0, has_batted_num = 1`)** and **did not bowl (`has_bowled_num = 0`)** vs **0/45 (`wickets = 0, has_bowled_num = 1`)**.

### Stage 1B — Pre-Match Node Context & 3 Ranking Pillars `x_ctx` $\in \mathbb{R}^{N \times 27}$ + Categorical Embeddings (Concatenated **after GRU**, **before GATCN**)
Why after the GRU? Because venue park factor (`0.945` at Perth), today's opposition strength, and Kohli's pre-match Bayesian rankings **apply to today's match**, not to his old matches 6 months ago!
- **Real observed values for Virat Kohli entering Match `1478904`:**
  - **The 3 CA-HBSS Ranking Pillars (`ASOF as_of_date = 2025-03-02 < 2025-10-19`):**
    - Batting Rank/Rating: `pre_r_bat = 1060.5`, uncertainty `pre_rd_bat = 98.4`, form `pre_recent_form_bat = +0.235`
    - Bowling Rank/Rating: `pre_r_bowl = 1310.7`, uncertainty `pre_rd_bowl = 215.1`
    - Fielding Rank/Rating: `pre_r_field = 950.0`, uncertainty `pre_rd_field = 150.0`
    - Composite Value Over Replacement: `pre_vorp_rating = 7.90`, `pre_r_allround = 28.8`, `rating_is_debutant = 0.0`
  - **Multi-Horizon Rolling Summaries (`w=10, w=20`):** decayed SR, shrunk economy, batting avg, bowling SR, `days_since_last_match_log`
  - **Venue & Opponent Context:** `venue_historical_park_factor = 0.945`, `opposition_bowling_quality_index`, `is_home`, `is_neutral`, `competition_tier`
  - **Learned Categoricals:** `format_emb(1 = ODI)` + `role_emb(role_idx)`
- Combined node vector entering GATCN:
  $$h_i^{(0)} = \text{LayerNorm}(\text{Proj}([\text{GRU}(x_{\text{seq},i}) \;\|\; x_{\text{ctx},i} \;\|\; e_{\text{fmt}} \;\|\; e_{\text{role},i}])) \in \mathbb{R}^d$$

### Stage 1C — Edge-Aware True Bipartite Graph (`edge_index` + `edge_attr` $\in \mathbb{R}^{E \times 5}$) (Enters **GATCN**)
- **Topology:** Strictly opposing-team edges (`Team A <-> Team B`) + self-loops (`u = v`). Zero teammate-to-teammate leakage in GAT attention.
- **Real observed edge in [`matchup_h2h_v6.parquet`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/data_v6/matchup_h2h_v6.parquet) for Match `1478904`:**
  - **Starc $\leftrightarrow$ Kohli (`< 2025-10-19`):** `h2h_balls = 681`, `h2h_runs = 508`, `h2h_wkts = 7`, `h2h_log_balls = 6.53`, `h2h_shrunk_sr = 75.7`, `h2h_shrunk_dismissal_rate = 0.338`, `h2h_prior_reliability = 0.958`
  - **Hazlewood $\leftrightarrow$ Kohli (`< 2025-10-19`):** `h2h_balls = 506`, `h2h_runs = 285`, `h2h_wkts = 11`, `h2h_shrunk_sr = 58.8`, `h2h_shrunk_dismissal_rate = 0.672`
  *(Note how Bayesian pseudo-count smoothing `(runs + 30) / (balls + 30)` protects rare matchups with only 2–3 balls faced!)*
- Inside `GATConv(..., edge_dim=5)`, attention coefficients $\alpha_{ij}$ jointly condition on `h_i`, `h_j`, **and** real historical confrontation stats `edge_attr_{ij}`!

### Stage 1D — Unclipped Multi-Task Heads & Improved Loss Function
- **Three Unclipped Linear Output Heads** (no `Softplus` floor in Z-scored space):
  1. **Batting Runs Head** (`pred_runs_z`)
  2. **Bowling Wickets Head** (`pred_wkts_z`)
  3. **Match Impact / Rating Head** (`pred_impact_z`, trained against composite Z-scored runs + wickets + fielding contributions)
- **Strict Train-Only Preprocessing (`year < 2023`):** Compare `StandardScaler` vs `RobustScaler` vs Format-Aware Z-scoring fitted **exclusively on `<2023`**.
- **Improved Multi-Task Loss:**
  1. Replace fixed loss with **Huber Loss** (compare $\delta \in \{0.5, 1.0, 1.5\}$) + **Kendall Uncertainty-Based Task Weighting** ($\frac{1}{2\sigma_k^2}\mathcal{L}_k + \log\sigma_k$) vs tuned fixed $\lambda_1, \lambda_2, \lambda_3$, AND evaluate **Poisson/Count NLL** for raw wickets/runs!
  2. Log `train/val` runs loss, wickets loss, rating loss separately every epoch + sample workload weighting ablation (without ever using target-match workload as an input!).

### Stage 2 — Strictly Post-Training: Eligibility, Pair Synergy & MILP (`S_ij` + SciPy HiGHS)
- **Completely isolated from training gradients.** Takes Stage 1 predicted value + final graph embeddings `emb_i`, applies `fact_match_participation` / BCCI availability eligibility, and runs SciPy `HiGHS` MILP (`15-player Squad` for Settings A & C; `11-player XI` for Setting B), comparing `Top-11 by predicted impact`, `Top-11 with role constraints`, `MILP without synergy`, and `MILP with synergy`.

---

## 4. Built & Verified Artifacts (Stage 1 Data Audit Complete)

- Script: [`build_feature_store_v6.py`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/build_feature_store_v6.py) (`1.58s` runtime)
- Config: [`src/config.py`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/src/config.py)
- Verified Parquet Stores:
  - [`data_v6/player_match_v6.parquet`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/data_v6/player_match_v6.parquet): **`199,704` rows**, **`9,085` matches**, **`42` sequence + `27` context/ranking features**, **`0` duplicates**, **`0` NaNs/Infs**, **`0` temporal leakage violations**
  - [`data_v6/matchup_h2h_v6.parquet`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/data_v6/matchup_h2h_v6.parquet): **`239,805` strict prior H2H opponent edges** across **`7,864` matches**
  - [`data_v6/data_audit_v6.json`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/data_v6/data_audit_v6.json)

---

## 5. Controlled Experiment 6 Roadmap (One Change at a Time Against Exp 5)

| Run ID | Controlled Change | Objective |
|---|---|---|
| **E6.0** | Clean Baseline Verification | Reproduce Exp 5 (`259,811` params) + compute full statistical + ranking metrics (`RMSE`, `R²`, `±5r/10r/15r`, `Spearman`, `NDCG@11`, format-wise) |
| **E6.1** | `v6` Expanded Features + 3 Ranking Pillars + Context (`x_seq` 42 + `x_ctx` 27) | Isolate gain from using all 14 tables & `r_bat/r_bowl/r_field` at fixed `L=5` |
| **E6.2** | Sequence Length & Format-Aware History Ablation | Compare `L ∈ {5, 10, 15, 20}` + format-specific history vs all-format history |
| **E6.3** | Edge-Aware Bipartite GATCN (`edge_dim=5` H2H Matchups) | Isolate gain from injecting the `239,805` prior Batter-vs-Bowler H2H edges |
| **E6.4** | Loss Function & Normalization Ablation | Compare `SmoothL1` vs `Huber` vs `Poisson/Distributional` + `Kendall Uncertainty Weighting` vs fixed `λ`, plus `RobustScaler` / format-aware scaling (strict `<2023` fit) |
| **E6.5** | Staged Hyperparameter Tuning & Capacity | Staged tuning of LR (`1e-4..1e-3`), WD, dropout, GRU/GAT hidden dims & heads, Cosine/Warmup LR scheduler, plus 4 rolling-origin folds (`2019..2022`) |
| **E6.6** | Combined Final Exp 6 + Uncertainty + Synergy Ablation | 3-seed ensemble, calibrated prediction intervals, and Stage 2 Top-11 vs Role-MILP vs Synergy-MILP comparison |
