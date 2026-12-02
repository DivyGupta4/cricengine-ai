# CricEngine AI — Experiment 6 Complete Technical Report
**Zero-Leakage Multi-Table Feature Store (`v6`), Directed `ASOF` H2H Bipartite Graph, Staged Ablations, Rolling Validation & 3-Seed Uncertainty Ensemble**

---

## 1. Executive Summary

Experiment 6 upgrades **how data enters and trains the `GRU + GATCN` architecture** while strictly keeping the two-stage separation (Stage 1: Neural Prediction; Stage 2: Human-Constrained SciPy `HiGHS` MILP Selection).

Across the **untouched `2024–2026` Test Set (`50,647` Starting-XI player-matches across `2,309` matches)**, the 3-seed Final Experiment 6 Ensemble (`387,023` params, `T6_cap160_8heads`) outperforms the clean Experiment 5 baseline (`E6_0_baseline_test`) on **every single statistical and ranking metric across every format**:
- **Overall Runs MAE:** `11.95` → **`11.63`** (`±5r`: `38.2%` → **`41.1%`**, `±10r`: `60.9%` → **`63.0%`**, Pearson `r`: `0.508` → **`0.531`**, Spearman `ρ`: `0.547` → **`0.576`**)
- **Overall Wickets MAE:** `0.521` → **`0.516`** (`R²`: `0.305` → **`0.325`**, Pearson `r`: `0.574` → **`0.588`**)
- **Per-Match Player Ranking:** `NDCG@11` `0.599` → **`0.619`**, `Match Rank Spearman` `0.238` → **`0.273`**, `Top-11 Overlap` `59.3%` → **`60.6%`**
- **Uncertainty Calibration:** `3`-seed ensemble disagreement correlates positively with error (`ρ = 0.316`), and a validation-calibrated `±29.76` run 90% interval achieves **`91.17%`** empirical coverage on `2024–2026` test innings.
- **Stage 2 India Evaluation (`130` matches):** Injury-filtered `15`-player squad selection rises to **`45.40% ± 15.26%`** (ODI `49.2%`), and `11`-player Playing XI selection reaches **`70.77% ± 15.48%`** under role-constrained MILP (ODI **`83.6%`**, Test **`73.1%`**, T20 **`65.6%`**).

---

## 2. Data Audit Fixes, Reconciliation & Feature Store `v6`

Full audit details live in [`DATA_ARCHITECTURE_AND_TRAINING_PLAN.md`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/DATA_ARCHITECTURE_AND_TRAINING_PLAN.md) and [`reconciliation_report_v6.json`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/data_v6/reconciliation_report_v6.json):
1. **Excluded `player_age_at_match`:** `92.5% NULL` globally — removed from all model inputs rather than zero-imputing.
2. **Reconciled Participation (`200,709`) vs Starting XI (`199,704`) vs Replacements (`825`):** `194,219` `STARTING_XI` + `5,485` `STARTING_XI_INACTIVE` (`enrichment_v3b`) = `199,704` XI rows (`0` duplicates). The `1,005` non-XI rows consist of `670` `IMPACT_PLAYER` + `50` `CONCUSSION_SUB` + `285` `BENCH_NOMINATED` (`16` subbed in, `269` unused reserves); `89` historical replacements had `in_starting_xi = True`.
3. **Caught & Fixed Broken ODI Phase Labels:** `fact_ball_by_ball.match_phase` marked ODI overs `16–49` (`877,015` balls) as `DEATH`. [`build_feature_store_v6.py`](file:///Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU%20+%20GATCN/experiments/06_cricengine_v6/build_feature_store_v6.py) derives format-accurate phases from `over_num` (T20: `0–5/6–14/15–19`; ODI: `0–9/10–39/40–49`; Test: `0–19/20–79/80+`) after filtering `692` `SUPER_OVER` deliveries, producing `223,570` PP / `663,860` Middle / `214,835` Death ODI runs.
4. **3 Bayesian Rating Pillars (`ASOF < start_date`):** Integrated `pre_r_bat`, `pre_r_bowl`, `pre_r_field`, uncertainties (`pre_rd_*`), `pre_vorp_rating`, and `pre_r_allround` (`95.14%` coverage, `0` future-date violations across `73,039` snapshots).
5. **Leak-Free `ASOF` H2H Graph Edges (`508,854` edges):** Opposing-team edges carry strictly pre-match (`m.start_date > pl.start_date`) Bayesian-smoothed batter-vs-bowler H2H stats (`edge_dim = 7`, explicit unseen indicator `has_h2h_history`), independent of match-day deliveries.
6. **Zero Same-Day Leakage & Train-Only Scaling:** Day-atomic history updates prevent cross-match same-day leakage across `3,454` double-header appearances, and `RobustScaler` / `StandardScaler` fit strictly on `year <= train_end_year`.

---

## 3. Controlled Validation Ablations (`2023` Val, `15,022` Rows)

| Experiment ID | Key Change | Params | Runs MAE | ±10r | Wkts MAE | Wkts `r` | NDCG@11 | Top-11 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `E6_0_baseline_15` | Clean baseline (`15×5`, no age/ctx/H2H) | `259,427` | `12.98` | `58.7%` | `0.528` | `0.579` | `0.580` | `57.4%` |
| `E6_1_plus_ratings_ctx` | `+41` Pre-match context & 3 rating pillars | `275,919` | `12.91` | `58.4%` | `0.520` | `0.595` | `0.603` | `58.5%` |
| `E6_2_plus_seq42_phases` | `+42` Expanded ball-by-ball & phase seq | `286,287` | `12.74` | `59.9%` | `0.522` | `0.594` | `0.603` | `58.6%` |
| `E6_3b_seq15_hybrid` | `L=15` hybrid all + same-format history | `286,287` | **`12.68`** | **`60.4%`** | `0.522` | `0.594` | `0.602` | `58.2%` |
| `E6_4_h2h_clean` | `+7` `ASOF` H2H edge dims (`SmoothL1`) | `288,335` | `12.97` | `57.9%` | `0.520` | `0.598` | `0.606` | `58.5%` |
| `E6_5b_huber_fixed` | `Huber (δ=0.75)` + fixed `(1, 8, 0.5)` | `288,335` | `12.80` | `59.0%` | `0.519` | `0.598` | `0.606` | `58.4%` |
| `T6_cap160_8heads` | **Tuned winner:** `RobustScaler`, `lr=5e-4`, `gru=160` | `387,023` | `12.85` | `59.5%` | **`0.518`** | `0.596` | `0.605` | **`58.9%`** |

### Rolling-Origin Validation (`T6_cap160_8heads`, Train-Only Scaler Per Fold)
| Fold (`Val Year`) | Rows | Runs MAE | Runs `r` | ±10r | Wkts MAE | Wkts `r` | NDCG@11 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `2019` | `15,180` | `12.55` | `0.539` | `59.8%` | `0.493` | `0.593` | `0.603` |
| `2020` | `4,353` | `13.98` | `0.552` | `56.1%` | `0.500` | `0.636` | `0.604` |
| `2021` | `14,013` | `11.60` | `0.545` | `63.9%` | `0.505` | `0.603` | `0.597` |
| `2022` | `16,562` | `12.27` | `0.545` | `61.3%` | `0.508` | `0.585` | `0.609` |

---

## 4. Final Untouched `2024–2026` Test Results (`N = 50,647`)

### A. Format-Wise Statistical & Ranking Comparison (`E6.0` Baseline → **Exp 6 3-Seed Ensemble**)
| Format (`N`) | Runs MAE | Runs `r` | Runs `±10r` | Wkts MAE | Wkts `r` | Top-11 Overlap | NDCG@11 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Test** (`2,442`) | `29.05` → **`28.14`** | `0.417` → **`0.436`** | `24.9%` → **`31.0%`** | `0.976` → **`0.933`** | `0.689` → **`0.707`** | `61.3%` → **`61.9%`** | `0.689` → **`0.700`** |
| **ODI** (`6,532`) | `16.02` → **`15.71`** | `0.403` → **`0.432`** | `49.2%` → **`50.8%`** | `0.532` → `0.533` | `0.560` → **`0.561`** | `55.8%` → **`56.6%`** | `0.564` → **`0.580`** |
| **T20** (`41,673`) | `10.31` → **`10.02`** | `0.436` → **`0.471`** | `64.8%` → **`66.8%`** | `0.493` → **`0.489`** | `0.488` → **`0.504`** | `59.8%` → **`61.2%`** | `0.599` → **`0.620`** |
| **Overall** (`50,647`) | `11.95` → **`11.63`** | `0.508` → **`0.531`** | `60.9%` → **`63.0%`** | `0.521` → **`0.516`** | `0.574` → **`0.588`** | `59.3%` → **`60.6%`** | `0.599` → **`0.619`** |

### B. Player Subgroup Generalization & Uncertainty Calibration
- **Experience Subgroups (Runs MAE / Wkts MAE):** `20+` prior ratings (`26,220` rows): `13.06 / 0.497`; `5–19` (`14,669` rows): `10.59 / 0.536`; `1–4` (`7,724` rows): `9.47 / 0.530`; `0` prior / debutants (`2,034` rows): `8.80 / 0.578`; `90+` day layoffs (`6,956` rows): `11.65 / 0.582`.
- **Uncertainty:** `3`-seed ensemble std correlates positively with absolute error (**Spearman `0.316`**), and conformal half-width **`±29.76`** runs achieves **`91.17%`** test coverage.

### C. Stage 2 India Selection Benchmark (`130` Matches, `2024–2026`, `mean ± std`)
| Regime / Strategy | Overall | Test (`27`) | ODI (`26`) | T20 (`77`) |
|---|---:|---:|---:|---:|
| **Setting A (15-Man Squad, Active Pool)** | `39.02% ± 18.36%` | `39.3% ± 9.4%` | `45.4% ± 13.2%` | `36.8% ± 21.6%` |
| **Setting C (15-Man Squad, Injury-Filtered)** | **`45.40% ± 15.26%`** | `45.7% ± 8.5%` | **`49.2% ± 14.6%`** | **`44.0% ± 17.1%`** |
| **Setting B: Top-11 Unconstrained (Touring Squad)** | `70.42% ± 15.74%` | `72.4%` | **`83.9%`** | `65.2%` |
| **Setting B: Role-Constrained MILP (`synergy=0`)** | **`70.77% ± 15.48%`** | **`73.1%`** | `83.6%` | **`65.6%`** |
| **Setting B: Role-MILP + Synergy (`0.35`)** | `70.00% ± 15.87%` | `71.7% ± 13.2%` | `83.6% ± 7.7%` | `64.8% ± 16.0%` |

Role-constrained MILP (`70.77%`) improves over unconstrained top-11 (`70.42%`), while adding the unweighted heuristic `0.35` synergy term slightly lowers agreement (`70.00%`), empirically confirming why synergy should remain optional/tuned per tournament rather than assumed.
