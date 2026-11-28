# Experiment 5 Report — Scaled True-Bipartite GRU + GATCN (`259,811` Parameters)

## 1. Architectural Upgrades Over Experiment 3

| Aspect | Experiment 3 (`MultiFormat_GRU_GATCN`) | Experiment 5 (`BipartiteScaled_GRU_GATCN`) |
| :--- | :--- | :--- |
| **Trainable Parameters** | `92,979` | **`259,811`** (2.79× scaling) |
| **Graph Topology (`edge_index`)** | Complete graph (`22 × 22`, teammate + opponent edges) | **True Bipartite Graph** (`p_teams[:, None] != p_teams[None, :]`: strictly `Team A <-> Team B` opponent edges + self-loops) |
| **Dimensions** | `format_emb=16`, `gru_hidden=64`, `gat_hidden=64` (`4` heads) | `format_emb=32`, `gru_hidden=128`, `gat_hidden=128` (`8` heads) |
| **Output Regression Heads** | Clipped via `nn.Softplus()` (created negative Z-score floor) | **Linear (Unclipped)** — predicts across negative & positive Z-scores |
| **Rating Supervision** | `rating_head` left unsupervised | **Directly supervised** (`0.5 * SmoothL1Loss(rating, runs_z + wkts_z)`) |
| **Z-Score Scaler Scope** | Full dataset (`2001–2026`) | **Strictly `< 2023` Training split only** (eliminates future scaler leakage) |
| **Convergence** | Best Epoch `21` (Val Loss `3.0822`) | **Best Epoch `18` (Val Loss `2.4987`)** |

---

## 2. Format-Wise Regression & Tolerance Accuracy (`N = 50,647` Test Player-Matches, `2024–2026`)

Metrics evaluated across all `2,309` international & franchise test matches using the `< 2023` scaler (`mean ± std` unstandardization):

| Format | Sample Size (`N`) | Runs MAE | Runs `r` | Runs `±10r` | Runs `±15r` | Runs `±20r` | Wkts MAE | Wkts `r` | Wkts `±0.5w` | Wkts `±1.0w` | Rating `r` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Test** | `2,442` | `28.78` | `0.421` | `27.8%` | `41.6%` | `50.3%` | `0.961` | `0.686` | `58.9%` | `68.6%` | `0.356` |
| **ODI** | `6,532` | `16.14` | `0.409` | `47.3%` | `61.7%` | `73.9%` | `0.536` | `0.551` | `63.2%` | `79.8%` | `0.163` |
| **T20** | `41,673` | `10.48` | `0.442` | `62.8%` | `78.4%` | `87.9%` | `0.491` | `0.495` | `63.7%` | `84.3%` | `0.302` |
| **Overall** | `50,647` | **`12.09`** | **`0.513`** | **`59.1%`** | **`74.5%`** | **`84.3%`** | **`0.520`** | **`0.576`** | **`63.4%`** | **`83.0%`** | **`0.459`** |

Compared to Experiment 3 (`Runs MAE = 16.55`, `±10r = 24.70%`, `Wkts MAE = 0.775`, `±0.5w = 16.93%`), removing `Softplus()` and using scaled true-bipartite GATCN reduced Runs MAE by **27.0%**, reduced Wickets MAE by **32.9%**, more than doubled `±10 runs` accuracy (**`24.7% -> 59.1%`**), and nearly quadrupled `±0.5 wickets` accuracy (**`16.9% -> 63.4%`**).

---

## 3. Stage 2: Human-Constrained Synergy & MILP Selection (`130` India Matches, `2024–2026`)

Synergy scoring (`S_ij`) and MILP constraint solving (SciPy `HiGHS` + McCormick linearization) remain strictly outside neural training and are applied post-prediction using standard BCCI constraints (`Setting A` & `Setting C` select a **15-player Squad**; `Setting B` selects an **11-player Playing XI** from the series squad):

| Selection Setting | Overall (`mean ± std`) | Test | ODI | T20I |
| :--- | :---: | :---: | :---: | :---: |
| **Setting A (15-Man Squad from Active Pool)** | **`39.78% ± 15.31%`** (XI Cov: `37.76%`) | `40.3% ± 9.0%` | **`50.5% ± 9.0%`** | `36.0% ± 17.0%` |
| **Setting C (15-Man Squad, Injury-Filtered)** | **`43.53% ± 12.93%`** (XI Cov: `41.89%`) | `45.8% ± 7.6%` | `46.4% ± 10.4%` | `41.8% ± 14.9%` |
| **Setting B (11-Man Playing XI from Touring Squad)** | **`70.00% ± 14.66%`** | **`73.7% ± 11.1%`** | **`80.4% ± 7.6%`** | **`65.2% ± 15.4%`** |

### Win vs Loss Breakdown (Setting B — 11-Man XI)
- **Test:** Wins (`N=13`): `74.8% ± 12.4%` | Losses (`N=11`): `71.1% ± 8.9%` (**+3.7% higher in Wins**)
- **ODI:** Wins (`N=15`): `79.4% ± 9.4%` | Losses (`N=10`): `81.8% ± 4.3%`
- **T20:** Wins (`N=56`): `65.4% ± 14.0%` | Losses (`N=15`): `65.5% ± 16.6%`
