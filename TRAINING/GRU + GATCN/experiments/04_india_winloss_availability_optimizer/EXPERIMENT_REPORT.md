# CricEngine AI — Experiment 4: India Win/Loss Stratification & Availability-Constrained Optimization

**Date:** November 2026  
**Primary PDF:** `CRICENGINE_AI_TECHNICAL_REPORT.pdf` (803 KB)  
**Platform:** Apple MacBook Air M2 (8GB Unified Memory, MPS Metal Acceleration), PyTorch 2.15, PyG 2.8.1, DuckDB 2.0.1, SciPy 1.15 HiGHS.

---

## 1. Exact Dataset Breakdown & Feature Definitions

Starting-XI dataset (`in_starting_xi = TRUE`) across `feature_store_v3b/player_match/**/*.parquet`:
- **Grand Total (2001-12-19 to 2026-10-25):** **9,085 matches** | **6,951 unique starting players** (7,014 total in `dim_player_master`, 1,628 Indian) | **199,704 player-match rows**.
- **Train Split (`< 2023`):** 6,090 matches (753 Test, 2,115 ODI, 3,222 T20) | 134,035 rows | 840 India matches.
- **Validation Split (`2023`):** 686 matches (33 Test, 195 ODI, 458 T20) | 15,022 rows | 64 India matches.
- **Test Split (`2024–2026`):** 2,309 matches (111 Test, 297 ODI, 1,901 T20) | **50,647 rows** across all teams | **130 India National Team matches** (27 Test, 26 ODI, 77 T20).
- **Active India National Pool (`2021–2026` caps):** **92 Indian players** (45 Test, 60 ODI, 70 T20I).

### The 16 Player Tracking Features (`Config.FEATURE_COLS`)
`runs_scored`, `balls_faced`, `strike_rate`, `boundary_pct`, `dot_pct_faced`, `overs_bowled`, `runs_conceded`, `wickets_credited`, `economy_rate`, `bowling_strike_rate`, `catches_taken`, `total_fielding_involvements`, `batting_load`, `bowling_load`, `allrounder_balance_index`, `player_age_at_match`.

---

## 2. Standardization, Loss & Model Fixes Uncovered During Audit

1. **Exact Target Standardization (`train_full.py`):** Both inputs AND targets (`runs_scored`, `wickets_credited`) were Z-score standardized:
   - $y_{\text{runs}, z} = (\text{Runs} - 17.3983) / 27.2652 \implies \text{Runs MAE } 0.6069 \times 27.2652 = \mathbf{\pm 16.55\text{ runs}}$ per player-match.
   - $y_{\text{wkts}, z} = (\text{Wickets} - 0.6358) / 1.1817 \implies \text{Wickets MAE } 0.6558 \times 1.1817 = \mathbf{\pm 0.775\text{ wickets}}$ per player-match.
2. **Scoring Fix in Experiment 4:** Auditing `train_full.py` revealed `rating_head` was never connected to the loss (so its weights were untrained), while `batting_head` and `bowling_head` were trained. Experiment 4 scores players using the trained cricket match-equity score: $\text{Value} = \widehat{\text{Runs}}_{\text{raw}} + 20 \times \widehat{\text{Wickets}}_{\text{raw}}$ on true point-in-time trailing 5-match sequences standardized with `checkpoint['scaler_stats']`.

---

## 3. Empirical Results Across 130 India International Matches (2024–2026)

| Method / Regime | Candidate Pool | Overall Match % | Avg Matched (/11) |
| :--- | :--- | :--- | :--- |
| **Setting A: Active National Pool (Unfiltered)** | Top 36 role contenders from 92 active India-capped players (2021–2026) | **25.66%** | 2.8 / 11 |
| **Setting C: Injury & Retirement Filtered** | Setting A minus documented injuries/retirements (`IndiaPlayerPool.is_player_available`) | **30.70%** | 3.4 / 11 |
| **Setting B: Squad-Constrained (Finalized)** | Official ~15–18 touring series squad (`fact_match_participation`, $\pm 35$ days) | **69.65%** | **7.7 / 11** |

### Win vs Loss Breakdown by Format (Finalized Setting B)
| Format | Matches (W / L / D) | Setting A | Setting C | Setting B Overall | Setting B Wins % | Setting B Losses % |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Test** | 27 (13W / 11L / 3D) | 35.7% | 41.1% | **75.4%** | **75.5%** | 74.4% (+1.1%) |
| **ODI** | 26 (15W / 10L / 1NR) | 39.5% | 41.3% | **84.3%** | **84.2%** | 83.6% (+0.6%) |
| **T20I** | 77 (56W / 15L / 6NR) | 17.5% | 23.5% | **62.7%** | **63.8%** | 59.4% (+4.4%) |

*Note on Simpson's Paradox:* Within every individual format, Wins exceed Losses. The unstratified aggregate (Wins 69.26% vs Losses 70.71%, $p = 0.637$) shifts slightly because 56/84 Wins are T20Is (lower baseline ~62.7% due to bilateral rotation) while 21/36 Losses are Tests/ODIs (higher baseline ~75–84%).
