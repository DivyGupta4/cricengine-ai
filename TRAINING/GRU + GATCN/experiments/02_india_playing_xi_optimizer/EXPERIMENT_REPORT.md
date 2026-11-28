# Experiment 2 Report: Multi-Format GRU + GATCN & Constrained Indian Playing XI Optimizer

**Date:** 2026-11-26  
**Status:** Completed & Preserved  
**Target Hardware:** Apple Silicon MacBook Air M2 (8GB RAM, Metal Performance Shaders `mps`)  
**Objective:** End-to-end Deep Learning system to rate Indian cricketers across all three formats (Test, ODI, T20) and solve the constrained optimization problem to select the optimal Indian Playing XI for any fixture.

---

## 1. System Architecture

The architecture implements the four-stage framework defined in the project technical proposal:

1. **Multi-Format Ingestion:** Ingests historical Tests, ODIs, and T20s from the 528 MB data lake with format condition tokens ($0 = \text{Test}, 1 = \text{ODI}, 2 = \text{T20}$).
2. **Indian Candidate Pool (`src/india_pool.py`):** Filters eligible Indian players with tactical role classification (`BATTER`, `WICKETKEEPER`, `ALLROUNDER`, `PACE_BOWLER`, `SPIN_BOWLER`), batting hand (`LHB`/`RHB`), and bowling class (`PACE`/`SPIN`).
3. **Multi-Format GRU + GATCN (`src/model.py`):**
   - **Temporal GRU:** Encodes trailing 5-match sequence of 16 normalized performance features per player, conditioned on format embeddings.
   - **Spatial GATCN:** Multi-head Graph Attention (4 heads, hidden dimension 64) learning tactical matchup interactions.
   - **Pairwise Synergy Matrix ($S_{ij}$):** Extracted from cross-attention latent cosine affinity, combined with tactical Left-Right combination disruption bonuses ($S_{ij}^{L/R}$) and complementary Pace-Spin bowling bonuses ($S_{ij}^{\text{bowl}}$).
4. **Constrained Playing XI Optimizer (`src/optimizer.py`):**
   - Mixed-Integer Linear Program (MILP) solved via `scipy.optimize.milp`.
   - Linearized quadratic synergy terms via McCormick envelopes for guaranteed global optimality.

---

## 2. Mathematical Optimization Formulation

$$\max_z \sum_{i=1}^N z_i \cdot R_i^{(\text{format})} + \sum_{i=1}^N \sum_{j=1}^N z_i z_j \cdot S_{ij}$$

Subject to:
1. $\sum_{i=1}^N z_i = 11$ (Exactly 11 players)
2. $\sum_{i \in \text{Keepers}} z_i \ge 1$ (At least 1 Wicketkeeper)
3. $\sum_{i \in \text{Frontline Bowlers}} z_i \ge 3$ (At least 3 dedicated frontline bowlers)
4. $\sum_{i \in \text{Bowling Options}} z_i \ge 5$ (At least 5 viable bowling options)
5. $\sum_{i \in \text{Pace}} z_i \ge k_{\text{pace}}$ (Pitch-specific pace minimum)
6. $\sum_{i \in \text{Spin}} z_i \ge k_{\text{spin}}$ (Pitch-specific spin minimum)
7. $\sum_{i \in \text{Batters+Keepers+AR}} z_i \ge 6$ (Batting depth)
8. $\sum_{i \in \text{Pure Batters}} z_i \le 5$ (Prevents top-heavy lineups)
9. $z_i \in \{0, 1\}$ (Binary decision variable per player)

---

## 3. Training & Validation Execution

- **Dataset Size:** 2,353 match graphs across all formats:
  - Tests: 753 matches
  - ODIs: 800 matches
  - T20s: 800 matches
- **Validation Dataset:** 686 matches (2023–2024 out-of-sample)
- **Epochs:** 10
- **Loss Progression:**
  - Initial Train Loss: `4.4015` → Final Train Loss: `3.9794`
  - Best Validation Loss: `3.0900`
- **Saved Weights:** `experiments/02_india_playing_xi_optimizer/checkpoints/best_multiformat_gru_gatcn.pt`

---

## 4. Selection Results Across Formats

### Scenario 1: T20I — India vs Australia (M. Chinnaswamy Stadium, Balanced)
* **Team Score:** 951.16 (Skill: 905.32, Synergy: 45.84)
* **Selected XI:**
  1. V Kohli (Batter, 95.0 Elo)
  2. Shubman Gill (Batter, 94.3 Elo)
  3. S Dhawan (Batter, 91.6 Elo)
  4. RG Sharma (Batter, 91.3 Elo)
  5. SK Raina (Batter, LHB, 85.8 Elo)
  6. KL Rahul (Wicketkeeper, 93.1 Elo)
  7. Hardik Pandya (All-Rounder, Pace, 79.9 Elo)
  8. Washington Sundar (All-Rounder, 76.9 Elo)
  9. Piyush Chawla (Leg-Spin Bowler, 67.9 Elo)
  10. Bhuvneshwar Kumar (Pace Bowler, 65.5 Elo)
  11. Yuzvendra Chahal (Spin Bowler, 64.2 Elo)
* **Tactical Balance Audit:** 1 Keeper, 5 Bowling Options, 2 Spinners, 3 Pacers, Left-Right batting pairs.

---

### Scenario 2: Test Match — India vs England (Lord's, Green Top / Seam-Friendly)
* **Team Score:** 943.20 (Skill: 907.31, Synergy: 35.90)
* **Tactical Adaptation:**
  - Model dynamically elevated **Jasprit Bumrah to #1 (95.0 Elo)** and **Mohammed Shami to 90.3 Elo** as elite green-top seamers.
  - Selected **Ishant Sharma (84.4 Elo)** for hard-length pace.
  - Selected **Ajinkya Rahane (75.7 Elo)** for middle-order red-ball stability.
  - Selected **R Ashwin (78.8 Elo)** for spin control and lower-order resistance.
* **Selected XI:** Rohit, Gill, Dhawan, Kohli, Rahane, KL Rahul (WK), Ashwin, Bumrah, Shami, Ishant Sharma, Kuldeep Yadav.

---

### Scenario 3: ODI — India vs South Africa (Wankhede Stadium, Mumbai)
* **Team Score:** 955.05 (Skill: 909.82, Synergy: 45.23)
* **Selected XI:** Kohli, Gill, Rahane, Rohit, Raina, Rahul (WK), Hardik, Sundar, Chawla, Bhuvi, Chahal.

---

## 5. Preserved Artifacts & Scripts

```
experiments/02_india_playing_xi_optimizer/
├── src/
│   ├── config.py                        # Configuration and constraints
│   ├── india_pool.py                    # Indian candidate player pool classifier
│   ├── model.py                         # MultiFormat_GRU_GATCN architecture
│   └── optimizer.py                     # Mixed-Integer Linear Program optimizer
├── checkpoints/
│   └── best_multiformat_gru_gatcn.pt    # Multi-format trained neural weights
├── train_multiformat.py                 # Multi-format training pipeline
├── select_india_playing_xi.py           # CLI evaluation script
└── EXPERIMENT_REPORT.md                 # This report
```

---

## 6. How to Run

```bash
cd "/Users/sunnycheerla/Documents/PLAKSHA/SEM5/DL/DLPROJECT/GRU + GATCN"
source .venv/bin/activate

# T20I Selection
python experiments/02_india_playing_xi_optimizer/select_india_playing_xi.py \
    --format T20 --opposition Australia --venue "M. Chinnaswamy Stadium, Bengaluru" --pitch balanced

# Test Match Selection (Green Top)
python experiments/02_india_playing_xi_optimizer/select_india_playing_xi.py \
    --format Test --opposition England --venue "Lord's, London" --pitch green_top

# ODI Selection
python experiments/02_india_playing_xi_optimizer/select_india_playing_xi.py \
    --format ODI --opposition "South Africa" --venue "Wankhede Stadium, Mumbai" --pitch balanced
```
