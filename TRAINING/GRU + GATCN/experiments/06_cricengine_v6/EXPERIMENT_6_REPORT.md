# CricEngine AI — Experiment 6 Complete Research Paper & Technical Report

**Title:** Zero-Leakage Multi-Format Spatio-Temporal Player Rating & Constrained Team Optimization (`GRU + Edge-Aware Bipartite GATCN + HiGHS MILP`)

---

## 1. Problem Statement & Core Modeling Challenges

International cricket squad (`15`-player) and Playing XI (`11`-player) selection requires forecasting individual match outcomes across three structurally incompatible formats (**Test**, **ODI**, **T20**) strictly from pre-match data, and then solving a constrained tactical selection problem under role balance and availability limits.

Prior CricEngine AI iterations (Experiments 3–5) used only **`16` columns over a `5`-match window** (~10% of the curated data lake) and suffered from four structural bottlenecks:
1. Omitted three pre-computed **CA-HBSS Bayesian skill rating pillars** (`r_bat`, `r_bowl`, `r_field` + uncertainties `rd_*` + `vorp_rating`).
2. Zero-imputed `player_age_at_match` despite being **`92.5% NULL`** globally.
3. Relied on raw upstream `match_phase` labels in `fact_ball_by_ball`, which mislabelled ODI overs `16–49` (`877,015` deliveries) as `DEATH`.
4. Ignored historical **batter-vs-bowler H2H matchups** inside GATCN message passing.

Experiment 6 preserves the **two-stage decoupled architecture** (Stage 1: Multi-Format GRU + Opponent-Only Bipartite GATCN; Stage 2: Strictly post-training SciPy HiGHS MILP) while rebuilding the entire data pipeline (`data_v6/`) with strict temporal integrity.

---

## 2. Chronological Splits & Complete 14-Table Data Lake Audit

### 2.1 Dataset Splits (`199,704` Starting-XI Player-Matches across `9,085` Matches)

| Split | Years | Test (M / Rows) | ODI (M / Rows) | T20 (M / Rows) | Total Matches / Rows | India Fixtures |
|---|---:|---:|---:|---:|---:|---:|
| **Train** | `2001–2022` | `753` / `16,567` | `2,115` / `46,592` | `3,222` / `70,876` | `6,090` / `134,035` | `840` (`184T`, `469O`, `187T20`) |
| **Validation** | `2023` | `33` / `726` | `195` / `4,287` | `458` / `10,009` | `686` / `15,022` | `64` (`8T`, `34O`, `22T20`) |
| **Test (Untouched)** | `2024–2026` | `111` / `2,442` | `297` / `6,532` | `1,901` / `41,673` | `2,309` / **`50,647`** | **`130`** (`27T`, `26O`, `77T20`) |
| **Archive Total** | `2001–2026` | `897` / `19,735` | `2,607` / `57,411` | `5,581` / `122,558` | **`9,085` / `199,704`** | **`1,034`** |

### 2.2 Complete Audit of All 14 DuckDB Tables & 5 External Parquet Stores

| Table / Store | Rows × Cols | Role in Experiment 6 | Key Audit Findings & Engineering Handling |
|---|---:|---|---|
| `dim_match` | `9,085 × 16` | Stage 1 Split & Tier | `match_format`, `start_date`, `competition_tier`, `team_1`, `team_2` |
| `dim_match_context` | `9,085 × 13` | Stage 1 Venue + Stage 2 Eval | `outcome_winner`/`result` strictly excluded from Stage 1 inputs; flags `197` no-results |
| `dim_player_master` + `enrichment_v3b` | `7,014 × 15` | ID Map + Role Emb + Stage 2 | `current_role` (6 roles); `age`/`batting_hand`/`style` `92.5–99.6%` NULL globally |
| `fact_ball_by_ball` + `fact_innings` | `4,383,700 × 21` | **Seq Phases + GAT H2H Edges** | Drops `692` `SUPER_OVER` balls; fixes ODI over phases (`0–9/10–39/40–49` → `223.6k/663.9k/214.8k` runs) + builds **`508,854` ASOF H2H edges** |
| `fact_delivery_dismissal` + `_fielder` | `136,691` / `94,926` | Stage 1 Bowling/Fielding | Separates catches, stumpings, run-outs (`7,875` unique run-outs vs `11,702` credited non-sub involvements) |
| `fact_match_participation` + `_v3b` | `200,709 × 10` | **Reconciled XI Filter + Squads** | Reconciles `194,219` + `5,485` inactive XI = `199,704` XI; `1,005` non-XI (`670` Impact, `50` Concussion, `285` Bench) |
| `fact_match_replacement` | `825 × 9` | Stage 1 Exclusion Audit | `736` in non-XI + `89` historical replacements marked `STARTING_XI` |
| `feature_store_v3b/player_match` | `200,709 × 51` | **Stage 1 Sequence (`42` cols)** | Upgraded `16` → `42` cols (`4s, 6s, position, maidens, dot_pct_bowled`, missing masks; dropped `player_age_at_match`) |
| `rolling_match` & `rolling_time` | `602,127` ea. | **Stage 1 Pre-Match Summaries** | `w=10/20` decayed/shrunk trends, `90d/365d` activity, `days_since_last_match` |
| `contextual_features` + `baselines` | `200,709 × 18` | Stage 1 Context | Venue park factors & opp quality indices (bypassed `100%`-NULL `career_powerplay_*` cols) |
| `rating_store_v4/player_rating_history` | `73,039 × 36` | **3 CA-HBSS Ranking Pillars** | `r_bat`, `r_bowl`, `r_field`, `rd_*`, `r_allround`, `vorp` via `ASOF < start_date` (`95.14%` hit, `0` leak violations) |
| `fact_pairwise_synergy_matrix` | `0 × 7` | Empty Schema Placeholder | Stage 2 computes `S_ij` post-training from neural embeddings |
| `fact_match_official`, `identity`, `dq`, `manifest` | Metadata | Provenance / Audit Only | Non-predictive administrative tables |
| `predictive_store_v4c` | `9,708` rows | Benchmark Only | External statistical hurdle reference; never leaked as inputs |

---

## 3. Methodology — Stage 1 & Stage 2 Architecture

![System Architecture](results/fig1_system_architecture_diagram.png)

### 3.1 Exact Layer & Mathematical Formulation (`387,023` Trainable Parameters)
1. **Train-Only RobustScaler & Day-Atomic Sequence Buffer:** Across `year <= train_end_year`, medians and IQRs normalize `x_seq` (`42` cols, clipped `[-10, 10]`) and `x_ctx` (`41` cols). Sequences `L=15` use a **hybrid split** (up to 7 same-format + 8 recent all-format games strictly `< start_date`, enforcing atomic day boundaries across `3,454` same-day double-header appearances).
2. **2-Layer Temporal GRU (`267,840` params):** Concatenates `format_emb` (`3 × 32`) at each timestep (`[22 × 15 × 74]`) → `GRU(74 → 160, 2 layers, dropout=0.15)` → `LayerNorm(160)` → `h_temp ∈ R^{22×160}`.
3. **Context, 3 Ranking Pillars & Role Fusion (`1,804 + 96` params):** `LayerNorm(41) → Linear(41→41) → ELU` fused with `h_temp` and `role_emb(6→16)` (`217` dims) → `Linear(217→128) → ELU`.
4. **Edge-Aware Bipartite GATCN (`36,096` params + `55,808` projections):** Connects strictly opposing teams (`Team A ↔ Team B`) plus self-loops (`264` directed edges in a 22-player fixture). Each edge carries `7` features (`is_self_loop`, `has_h2h_history`, `dir_is_batter_to_bowler`, `log1p(balls)`, Bayesian-smoothed SR & dismissal hazard with pseudo-count `m=30`, prior reliability). Two `GATConv` layers (`8` heads × `16` = `128`, then `1` head × `128`) + residual skip produce `e_i ∈ R^{22×128}`.
5. **Unclipped Linear Heads (`24,963` params) & Huber Objective:** Three linear heads (`128→64→ELU→1`, zero Softplus floor) predict standardized runs, wickets, and impact under weighted Huber (`δ = 0.75`, weights `1.0 : 8.0 : 0.5`).

![Worked Trace Match 1478904](results/fig6_tensor_flow_match1478904.png)

### 3.2 Stage 2 Post-Training Optimization (`MILP` + McCormick Linearization)
Keeping selection completely decoupled from neural training, Stage 2 solves $\max_z \sum_i R_i z_i + \lambda \sum_{i<j} 2 S_{ij} w_{ij}$ via SciPy `HiGHS` subject to `w_{ij} ≤ z_i, w_{ij} ≤ z_j, w_{ij} ≥ z_i + z_j - 1` and human/BCCI quotas (`15`-player Squads for Settings A & C; `11`-player Playing XIs for Setting B).

---

## 4. Training Curves, Controlled Ablations, Hyperparameter Sweep & Rolling Validation

![Training Validation Curves](results/fig2_training_validation_curves.png)
![Ablation and Tuning Charts](results/fig3_ablation_and_tuning_charts.png)

| Experiment ID (`2023` Validation) | Params | Best Ep | Runs MAE | ±10r | Wkts MAE | Wkts `r` | NDCG@11 | Rank `ρ` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `E6_0_baseline_15` (`Base 15×5`) | `259,427` | `5` | `12.98` | `58.7%` | `0.528` | `0.579` | `0.5801` | `0.1872` |
| `E6_1_plus_ratings_ctx` (`+3 Rankings & Ctx`) | `275,919` | `14` | `12.91` | `58.4%` | `0.520` | `0.595` | `0.6034` | `0.2326` |
| `E6_2_plus_seq42_phases` (`+42 Ball-by-Ball`) | `286,287` | `6` | `12.74` | `59.9%` | `0.522` | `0.594` | `0.6025` | `0.2287` |
| `E6_3b_seq15_hybrid` (`L=15 Hybrid`) | `286,287` | `6` | **`12.68`** | **`60.4%`** | `0.522` | `0.594` | `0.6025` | `0.2290` |
| `E6_4_h2h_clean` (`+ASOF H2H Edges`) | `288,335` | `16` | `12.97` | `57.9%` | `0.520` | **`0.598`** | `0.6057` | `0.2309` |
| `E6_5b_huber_fixed` (`Huber δ=0.75 Fixed`) | `288,335` | `9` | `12.80` | `59.0%` | `0.519` | **`0.598`** | `0.6058` | `0.2326` |
| `E6_5c_robust_scaler` (`RobustScaler`) | `288,335` | `16` | `12.78` | `58.8%` | `0.521` | `0.597` | **`0.6061`** | **`0.2343`** |
| **`T6_cap160_8heads`** (`Tuned Winner`) | **`387,023`** | `14` | `12.85` | `59.5%` | **`0.518`** | `0.596` | `0.6045` | — |

### Four Rolling-Origin Validation Folds (`T6_cap160_8heads`, Per-Fold Train-Only Scaler)
| Fold (`Val Year`) | Train End | Val Rows | Runs MAE | Runs `r` | ±10r Acc | Wkts MAE | ±0.5w Acc | NDCG@11 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `2019` | `≤ 2018` | `15,180` | `12.55` | `0.539` | `59.8%` | `0.493` | `65.8%` | `0.6035` |
| `2020` | `≤ 2019` | `4,353` | `13.98` | `0.552` | `56.1%` | `0.500` | `65.5%` | `0.6035` |
| `2021` | `≤ 2020` | `14,013` | `11.60` | `0.545` | `63.9%` | `0.505` | `64.2%` | `0.5965` |
| `2022` | `≤ 2021` | `16,562` | `12.27` | `0.545` | `61.3%` | `0.508` | `64.0%` | `0.6091` |

---

## 5. Final Untouched `2024–2026` Test Results & Stage 2 India Evaluation

![Untouched Test Format & Subgroup Generalization](results/fig4_test_format_and_subgroups.png)
![Match 1478904 Attention & Stage 2 Benchmark](results/fig5_match1478904_attention_and_stage2.png)

### 5.1 Format-Wise Regression, Tolerance & Ranking Metrics (`E6_0` Clean Baseline → **Final Exp 6 3-Seed Ensemble**)
| Format (`N`) | Runs MAE | RMSE | ±5r / ±10r / ±15r | Runs `r` / `ρ` | Wkts MAE | Wkts `r` | Top-11 % | NDCG@11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Test** (`2,442`) | `29.05` → **`28.14`** | `42.78` | `15.4% / 31.0% / 42.6%` | **`0.436`** / `0.497` | `0.976` → **`0.933`** | **`0.707`** | `61.3%` → **`61.9%`** | `0.689` → **`0.700`** |
| **ODI** (`6,532`) | `16.02` → **`15.71`** | `24.82` | `32.5% / 50.8% / 64.8%` | **`0.432`** / `0.496` | `0.532` → `0.533` | **`0.561`** | `55.8%` → **`56.6%`** | `0.564` → **`0.580`** |
| **T20** (`41,673`) | `10.31` → **`10.02`** | `16.11` | `43.9% / 66.8% / 80.7%` | **`0.471`** / `0.552` | `0.493` → **`0.489`** | **`0.504`** | `59.8%` → **`61.2%`** | `0.599` → **`0.620`** |
| **Overall** (`50,647`) | `11.95` → **`11.63`** | `19.53` | `41.1% / 63.0% / 76.8%` | **`0.531`** / `0.576` | `0.521` → **`0.516`** | **`0.588`** | `59.3%` → **`60.6%`** | `0.599` → **`0.619`** |

### 5.2 Subgroups, Uncertainty & Stage 2 (`130` India Matches)
- **Player Groups (`Runs MAE / Wkts MAE`):** Veteran `20+` (`13.06 / 0.497`), Mid `5–19` (`10.59 / 0.536`), Emerging `1–4` (`9.47 / 0.530`), Debutants (`8.80 / 0.578`), `90+` day layoffs (`11.65 / 0.582`).
- **Uncertainty:** 3-seed std correlates with error (**Spearman `0.316`**), and conformal half-width **`±29.76`** runs achieves **`91.17%`** test coverage.
- **Stage 2 India Selection (`mean ± std`):** Setting A (`15`-man active pool): `39.02% ± 18.36%`; **Setting C (`15`-man injury-filtered):** **`45.40% ± 15.26%`** (ODI `49.2%`); **Setting B (`11`-man XI):** **Role-Constrained MILP (`70.77% ± 15.48%`)** > `Top-11 Unconstrained` (`70.42%`) > `MILP + Fixed 0.35 Synergy` (`70.00%`).
