# CricEngine AI — Experiment 7 Complete Research Paper & Technical Report

**Title:** Pure White-Ball (`ODI + T20` Only) Zero-Leakage Spatio-Temporal Player Rating & Constrained Team Optimization (`GRU + Edge-Aware Bipartite GATCN + HiGHS MILP`)

---

## 1. Problem Statement, White-Ball Hypothesis & Core Modeling Challenges

Experiment 6 demonstrated that rebuilding the CricEngine AI data pipeline around all 14 DuckDB tables, three CA-HBSS Bayesian skill rating pillars, fixed ODI over-phase boundaries, strictly chronological (`< start_date`) ASOF Head-to-Head (`H2H`) edges, Huber loss (`δ=0.75`), and `RobustScaler` consistently improved forecasts across Test, ODI, and T20 cricket. However, combining red-ball multi-day **Test** matches (`897` matches, `19,735` Starting-XI rows, target standard deviation ≈ `45+` runs across multiple innings) alongside limited-overs white-ball cricket forces shared temporal GRU weights and target standardization scalers (`y_runs_mean = 17.40`, `y_runs_std = 27.27`) to compromise across fundamentally incompatible tactical regimes.

**Experiment 7 Core Intervention:** Completely remove the **Test** format from the dataset (`test_format_rows = 0`), retraining the exact same zero-leakage Experiment 6 workflow (feature engineering, controlled ablations `E7_0`–`E7_5c`, staged hyperparameter sweep `T1`–`T7`, 4 rolling-origin validation folds `2019–2022`, 3-seed ensemble, and Stage 2 HiGHS MILP benchmark) purely on limited-overs white-ball cricket (**`ODI + T20`**).

Two decoupled challenges remain central:
1. **Stage 1 — Pre-Match White-Ball Performance Forecasting:** Forecast each Starting-XI player's match batting runs, bowling wickets, and composite match impact strictly from history prior to `start_date`, handling zero-inflation (non-bowlers and tailenders), right-skewed white-ball scoring bursts, ODI (`50`-over) vs T20 (`20`-over) pacing shifts, and direct batter-vs-bowler H2H asymmetries.
2. **Stage 2 — Constrained White-Ball Selection:** Keep neural gradient updates completely isolated from combinatorial squad/XI selection (`SciPy HiGHS MILP`), enforcing BCCI white-ball tactical balance across **`103`** Indian National Team white-ball fixtures (`26` ODI + `77` T20 in `2024–2026`).

---

## 2. Chronological Splits & Complete White-Ball Data Lake Audit

### 2.1 Dataset Splits (`179,969` White-Ball Starting-XI Rows across `8,188` Matches, `0` Test Rows)

| Split | Period | ODI (Matches / Rows) | T20 (Matches / Rows) | Test Format | Total Matches / Rows | India White-Ball Fixtures |
|---|---:|---:|---:|---:|---:|---:|
| **Train** | `2002–2022` | `2,115` / `46,592` | `3,222` / `70,876` | **`0 / 0`** | `5,337` / `117,468` | `656` (`469` ODI, `187` T20) |
| **Validation** | `2023` | `195` / `4,287` | `458` / `10,009` | **`0 / 0`** | `653` / `14,296` | `56` (`34` ODI, `22` T20) |
| **Test (Untouched)** | `2024–2026` | `297` / `6,532` | `1,901` / `41,673` | **`0 / 0`** | `2,198` / **`48,205`** | **`103`** (`26` ODI, `77` T20) |
| **White-Ball Total** | `2002–2026` | `2,607` / `57,411` | `5,581` / `122,558` | **`0 / 0`** | **`8,188` / `179,969`** | **`815`** |

### 2.2 Complete Audit of `data_v7/` Construction & Integrity Guarantees

| Data Source / Table | Scope & Volume (White-Ball) | Role in Experiment 7 | Verified Audit & Zero-Leakage Handling |
|---|---:|---|---|
| `dim_match` + `dim_match_context` | `8,188` white-ball fixtures | Split & Pre-Match Venue | `match_format IN ('ODI', 'T20')`; `test_format_rows = 0`; `outcome_winner` excluded from Stage 1 |
| `dim_player_master` + `enrichment_v3b` | `6,786` active white-ball players | ID Map & `role_emb` | Maps `enriched_role` → 6 role classes; excludes `player_age_at_match` (`92.5%` NULL) |
| `fact_ball_by_ball` + `fact_innings` | `2,657,176` (`692` SO excluded) | **Seq Phases + H2H Edges** | Format-true over phases (`ODI` `0–9/10–39/40–49` → `223,644 / 664,075 / 214,855` runs; `T20` `0–5/6–14/15–19` → `461,409 / 657,986 / 368,959` runs) + **`414,214` ASOF H2H edges** (`7,047` matches) |
| `fact_delivery_dismissal` + `_fielder` | White-ball wickets/fielding | Stage 1 Bowling/Fielding | Separates catches, stumpings, and run-outs; excluded same-match targets from pre-match inputs |
| `fact_match_participation` + `_v3b` | `180,951` white-ball (`174,541` active + `6,410` other/inactive) | **Reconciled XI Filter + Squads** | Reconciles to **`179,969` Starting-XI** white-ball rows; `0` duplicate player-match rows |
| `feature_store_v3b/player_match` | `179,969` white-ball × `42` seq cols | **Stage 1 GRU Sequence** | Up to `42` sequence metrics (`4s, 6s, position, maidens, dot_pct_bowled`, phases, missingness masks) |
| `rolling_match` & `rolling_time` | `w=10/20`, `90d/365d` (`ODI+T20`) | **Stage 1 Context (`41` cols)** | Decayed/shrunk form trends, `days_since_last_match_log`, `matches_last_90d/365d`, missing masks |
| `contextual_features` + `baselines` | `179,969` rows | Stage 1 Context | Venue historical park factor, opposition bowling/batting quality, player-at-venue history |
| `rating_store_v4/player_rating_history` | `ASOF < start_date` | **3 CA-HBSS Ranking Pillars** | `r_bat, r_bowl, r_field, rd_*, vorp, form` (`95.2%` prior coverage; **`0` temporal leakage violations**) |
| Double-header day boundary buffer | `3,454` duplicate `(player_id, date)` pairs | Sequence Isolation | Strictly `< start_date` day-atomic history cutoff prevents cross-match same-day leakage (`6,908` rows isolated) |

---

## 3. Methodology — Stage 1 & Stage 2 Architecture (`T1_lr3e4_fixed`, `288,303` Params)

![System Architecture](results/fig1_system_architecture_diagram.png)

### 3.1 Exact Layer & Mathematical Formulation (`288,303` Trainable Parameters)
1. **Train-Only `RobustScaler` & Day-Atomic Sequence Buffer:** Fitted exclusively on `year <= train_end_year`, medians and IQRs normalize `x_seq` (`42` dims, clipped `[-10, 10]`) and `x_ctx` (`41` dims). White-ball training targets normalize via empirical mean/std (`15.0201 ± 22.3059` runs; `0.5437 ± 0.9468` wickets). Sequences `L=15` use a hybrid buffer (up to 7 same-format + 8 recent all-white-ball games `< start_date`).
2. **Format-Conditioned 2-Layer GRU (`177,728` params incl. `format_emb` & `gru_norm`):** White-ball `format_emb` (`Embedding(2, 32)` for `ODI=0`, `T20=1`, `64` params) is concatenated at each timestep (`[22 × 15 × 74]`) → `GRU(74 → 128, 2 layers, dropout=0.20)` (`177,408` params) → `LayerNorm(128)` (`256` params) → `h_temp ∈ R^{22×128}`.
3. **Context, 3 Ranking Pillars & Role Fusion (`49,516` params incl. projections):** `LayerNorm(41) + Linear(41→41) + ELU` (`1,804` params) + `role_emb(6→16)` (`96` params) concatenate with `h_temp` to `185` dims; `node_proj(185→128) + ELU` (`23,808` params) + skip `res_proj(185→128)` (`23,808` params).
4. **Edge-Aware Bipartite GATCN (`36,096` params):** Connects strictly opposing teams (`Team A ↔ Team B`) plus self-loops (`264` directed edges for 22 starters). `edge_attr ∈ R^7` encodes `[is_self_loop, has_h2h_history, dir_is_batter_to_bowler, log1p(h2h_balls), shrunk_sr, shrunk_dismissal_rate, prior_reliability]` (`m=30` smoothing). Two `GATConv` layers (`128→16×8`, then `128→128×1`, each `18,048` params with `LayerNorm`) yield `e_i ∈ R^{22×128}`.
5. **Unclipped Linear Heads (`24,963` params) & Huber Objective:** Three heads (`128→64→ELU→1`, `8,321` params each, zero Softplus floor) predict runs, wickets, and impact under weighted Huber (`δ = 0.75`, weights `1.0 : 8.0 : 0.5`), trained via `AdamW(lr=3e-4, wd=1e-4)` (`T1_lr3e4_fixed`).

![Worked Trace Match 1478904](results/fig6_tensor_flow_match1478904.png)

### 3.2 Concrete Worked Comparison on Match `1478904` (India vs Australia ODI, `2025-10-19`)
Filtering H2H histories strictly to white-ball (`ODI + T20`) changes Kohli vs Starc's edge from `681` multi-format balls / `7` wickets (dominated by Test red-ball spells) to **`204` white-ball balls / `230` runs / `1` wicket** (`shrunk_sr = 111.1`, `dismissal_rate = 0.256`, `reliability = 0.872`). With teammate edges blocked (`0.0000` vs `W Sundar 0.1065` and `AR Patel 0.1051` in Exp 3), incoming GAT1 attention into Kohli originates strictly from Australia (`MP Kuhnemann 0.1038`, `NT Ellis 0.0979`, `C Connolly 0.0882`, `TM Head 0.0853`, `MR Marsh 0.0834`, `MA Starc 0.0759`). Exp 7 Seed 42 predicts Starc at **`3.27 runs / 1.00 wickets`** (actual: `0r / 1w`) and Kohli at **`30.63 runs / -0.02 wickets`** (`rating_z = +0.339`).

### 3.3 Stage 2 Post-Training Optimization (`MILP` + McCormick Linearization)
Stage 2 maps predicted match equity `R_i = 0.5·(pred_runs_i + 20·pred_wkts_i) + 0.5·(20·pred_impact_i)` (min-max scaled to `[50, 95]`) and graph embeddings `e_i` into `SciPy HiGHS MILP`: maximizing $\sum_i R_i z_i + \lambda \sum_{i<j} 2 S_{ij} w_{ij}$ under McCormick linearization (`w_{ij} <= z_i, z_j; w_{ij} >= z_i + z_j - 1`) and white-ball BCCI role quotas (`15`-man Touring Squads for Settings A & C; `11`-man XIs for Setting B).

---

## 4. Training Curves, Controlled Ablations, Tuning Sweep & Rolling Validation

![Training Validation Curves](results/fig2_training_validation_curves.png)
![Ablation and Tuning Charts](results/fig3_ablation_and_tuning_charts.png)

### 4.1 Complete Controlled `2023` White-Ball Validation Ladder (`14,296` Rows)

| Experiment ID | Params | Best Ep | Runs MAE | ±10r Acc | Wkts MAE | Wkts `r` | NDCG@11 | Rank `ρ` | Top-11 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `E7_0_baseline_15` (`Base 15×5`) | `259,395` | `12` | `12.18` | `59.1%` | `0.503` | `0.525` | `0.5809` | `0.1968` | `57.1%` |
| `E7_1_plus_ratings_ctx` (`+3 Rankings & Ctx`) | `275,887` | `15` | `11.99` | `60.9%` | `0.503` | **`0.537`** | `0.6047` | **`0.2368`** | `58.8%` |
| `E7_2_plus_seq42_phases` (`+42 Ball-by-Ball`) | `286,255` | `9` | `11.95` | `61.3%` | `0.501` | **`0.537`** | `0.5999` | `0.2254` | **`59.0%`** |
| `E7_3_seq10_hybrid` (`L=10 Hybrid`) | `286,255` | `15` | `11.98` | `61.2%` | `0.501` | `0.528` | `0.6028` | `0.2304` | `58.7%` |
| `E7_3b_seq15_hybrid` (`L=15 Hybrid`) | `286,255` | `4` | `12.12` | `59.0%` | `0.502` | `0.536` | `0.5977` | `0.2243` | `57.8%` |
| `E7_4_h2h_clean` (`+ASOF H2H Edges`) | `288,303` | `14` | `12.07` | `59.4%` | **`0.497`** | `0.531` | `0.6028` | `0.2337` | `58.3%` |
| `E7_5a_huber_uncertainty` (`Huber+Kendall`) | `288,303` | `10` | **`11.93`** | `60.4%` | `0.503` | `0.535` | **`0.6068`** | `0.2351` | `58.6%` |
| `E7_5b_huber_fixed` (`Huber δ=0.75 Fixed`) | `288,303` | `10` | **`11.93`** | `61.1%` | `0.499` | `0.533` | `0.6008` | `0.2287` | `58.4%` |
| `E7_5c_robust_scaler` (`RobustScaler`) | `288,303` | `12` | `11.95` | **`61.6%`** | `0.505` | `0.534` | `0.6017` | `0.2358` | `58.8%` |
| **`T1_lr3e4_fixed`** (`Tuned Winner`, score `1.5296`) | **`288,303`** | `14` | `11.95` | `61.5%` | `0.499` | `0.531` | `0.5974` | `0.2278` | `58.2%` |

### 4.2 Staged Hyperparameter Sweep (`T1`–`T7`) & Four Rolling-Origin Validation Folds

| Tuning Config (`2023` Val) | Params | Best Ep | Composite Score | Runs MAE | ±10r | Wkts MAE | NDCG@11 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`T1_lr3e4_fixed` (Winner)** | **`288,303`** | `14` | **`1.5296`** | `11.95` | `61.5%` | `0.499` | `0.5974` |
| `T7_std_lr5e4_drop01` | `288,303` | `11` | `1.5308` | `11.95` | `61.6%` | `0.499` | **`0.5993`** |
| `T6_cap160_8heads` | `386,991` | `7` | `1.5309` | `12.06` | `61.0%` | **`0.497`** | `0.5948` |
| `T5_cap96_4heads` | `176,879` | `16` | `1.5313` | `11.97` | `61.8%` | `0.499` | `0.5990` |
| `T4_lr5e4_cosine` | `288,303` | `15` | `1.5317` | **`11.85`** | **`62.5%`** | `0.502` | `0.5986` |
| `T2_lr5e4_fixed` | `288,303` | `15` | `1.5318` | `11.92` | `62.0%` | `0.501` | `0.5988` |
| `T3_lr5e4_drop010` | `288,303` | `5` | `1.5392` | `11.96` | `62.1%` | `0.503` | `0.5911` |

| Rolling Fold (`Val Year`) | Train End | Val Rows | Runs MAE | Runs `r` | ±10r Acc | Wkts MAE | ±0.5w Acc | NDCG@11 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2019` | `≤ 2018` | `14,388` | `11.46` | `0.486` | `63.4%` | `0.482` | `66.1%` | `0.5869` |
| `2020` | `≤ 2019` | `3,869` | `12.34` | `0.514` | `59.7%` | `0.458` | `65.7%` | `0.5892` |
| `2021` | `≤ 2020` | `13,090` | `10.51` | `0.473` | `64.7%` | `0.479` | `66.9%` | `0.5930` |
| `2022` | `≤ 2021` | `15,614` | `11.24` | `0.469` | `63.8%` | `0.485` | `65.3%` | `0.6052` |

---

## 5. Final Untouched `2024–2026` White-Ball Test Results & Exp 6 Comparison

![Untouched Test Format & Subgroup Generalization](results/fig4_test_format_and_subgroups.png)
![Match 1478904 Attention & Stage 2 Benchmark](results/fig5_match1478904_attention_and_stage2.png)

### 5.1 Format-Wise Regression, Tolerance & Ranking Metrics (`E7_0` Baseline → **Exp 7 3-Seed Ensemble**)
| Format (`N`) | Runs MAE | RMSE | ±5r / ±10r / ±15r | Runs `r` / `ρ` | Wkts MAE | Wkts `r` | ±0.5w % | Top-11 % | NDCG@11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **ODI** (`6,532`) | `15.88` → **`15.69`** | `24.98` | `33.2% / 51.4% / 65.3%` | **`0.431`** / `0.493` | `0.535` → **`0.531`** | **`0.560`** | `64.0%` | `55.4%` → **`56.1%`** | `0.558` → **`0.572`** |
| **T20** (`41,673`) | `10.31` → **`9.93`** | `16.20` | `45.4% / 67.7% / 81.1%` | **`0.472`** / `0.552` | `0.491` → **`0.485`** | **`0.502`** | `65.4%` | `59.7%` → **`61.3%`** | `0.602` → **`0.622`** |
| **Overall** (`48,205`) | `11.07` → **`10.71`** | `17.64` | `43.8% / 65.5% / 79.0%` | **`0.476`** / `0.553` | `0.497` → **`0.491`** | **`0.514`** | `65.2%` | `59.1%` → **`60.6%`** | `0.596` → **`0.615`** |

### 5.2 Direct Impact of Removing the `Test` Format (`Exp 6 Mixed` → `Exp 7 White-Ball Only`)
- **ODI (`6,532` test rows):** Runs MAE `15.71 → 15.69`, `±10r` tolerance `50.8% → 51.4%`, Wickets MAE `0.533 → 0.531`, Stage 2 Role-MILP XI overlap `83.6% → 83.9%`.
- **T20 (`41,673` test rows):** Runs MAE **`10.02 → 9.93`** (breaks below 10 runs!), `±10r` tolerance **`66.8% → 67.7%`**, Wickets MAE `0.489 → 0.485`, Match NDCG@11 `0.620 → 0.622`, Stage 2 Role-MILP XI overlap `65.6% → 66.0%`.
- **Efficiency Gain:** Removing Test format shrinks the optimal model from `387,023` parameters (`T6_cap160_8heads`) down to `288,303` parameters (`T1_lr3e4_fixed`, −`25.5%` parameters) while consistently improving white-ball forecast fidelity and selection accuracy.

### 5.3 Subgroups, Uncertainty & Stage 2 White-Ball India Selection (`103` Matches)
- **Player Subgroups (`Runs MAE / Wkts MAE`):** Veteran `20+` (`24,990` rows: `12.13 / 0.480`), Mid `5–19` (`13,998` rows: `9.76 / 0.504`), Emerging `1–4` (`7,303` rows: `8.44 / 0.496`), Debutants `0` (`1,914` rows: `7.84 / 0.526`), `90+` day layoffs (`6,337` rows: `10.08 / 0.529`).
- **Uncertainty Calibration:** 3-seed std (`mean = 0.551` runs, `0.027` wkts) correlates positively with absolute residual (**Spearman `0.275`**); conformal 90% half-width **`±27.68`** runs calibrated on 2023 validation achieves **`91.41%`** empirical test coverage.
- **Stage 2 India Selection (`103` White-Ball Fixtures: `26` ODI + `77` T20):**
  - Setting A (`15`-man active national pool): `39.20% ± 19.74%` (`ODI: 49.3%`, `T20: 35.8%`, `XI Cov: 36.7%`).
  - **Setting C (`15`-man injury-filtered):** **`44.00% ± 17.45%`** (`ODI: 49.2%`, `T20: 42.2%`, `XI Cov: 42.1%`).
  - **Setting B (`11`-man XI from Squad):** **Role-Constrained MILP (`70.52% ± 16.62%`, `ODI: 83.9%`, `T20: 66.0%`)** > `Top-11 Unconstrained` (`70.43% ± 16.04%`, `ODI: 83.6%`, `T20: 66.0%`) > `MILP + Fixed 0.35 Synergy` (`69.55% ± 16.34%`, `ODI: 82.9%`, `T20: 65.1%`).
