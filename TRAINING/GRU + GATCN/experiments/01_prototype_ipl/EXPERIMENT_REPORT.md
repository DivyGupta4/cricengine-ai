# Experiment 1 Report: GRU + GATCN Prototype on IPL Data

**Date:** 2026-11-26  
**Status:** Completed & Preserved  
**Objective:** Verify execution feasibility of Spatio-Temporal Deep Learning (GRU + GATCN) on an Apple Silicon M2 MacBook Air (8GB RAM).

---

## 1. Scope & Execution
- **Dataset:** Indian Premier League (IPL) T20 matches (1,243 matches from 2008 to 2026).
- **Split Strategy:**
  - **Train:** 950 matches (2008–2022)
  - **Validation:** 74 matches (2023)
  - **Out-of-Sample Test:** 219 matches (2024–2026)
- **Model:**
  - **GRU (Temporal):** 2 layers, hidden dimension 64, dropout 0.2. Ingests trailing 5-match sequence of 16 normalized performance features.
  - **GATCN (Spatial/Matchup):** 2 GATConv layers, 4 attention heads, hidden dimension 64, dropout 0.2, with residual connections and layer normalization.
  - **Output Heads:** Multi-task regression predicting runs scored and wickets taken.
- **Hardware Backend:** Apple Silicon MPS (`torch.device("mps")`).

---

## 2. Key Results & Metrics
- **Total Trainable Parameters:** 87,746
- **Training Time:** **19 seconds (0.32 minutes)** for 10 epochs.
- **Memory Consumption:** < 1.5 GB RAM (zero OOM issues on 8GB MacBook Air).
- **Convergence:**
  - Initial Train Loss: `4.1682` → Final Train Loss: `3.7736`
  - Initial Val Loss: `4.0132` → Best Val Loss: `3.9428` (Epoch 6)
- **Out-of-Sample Test Evaluation (2024–2026 IPL, 4,695 inferences):**
  - **Batting Runs MAE:** `0.79` (normalized scale)
  - **Batting Runs RMSE:** `1.02`
  - **Bowling Wickets MAE:** `0.740` (normalized scale)
  - **Bowling Wickets RMSE:** `0.924`

---

## 3. Preserved Artifacts
- **Model Checkpoint:** `experiments/01_prototype_ipl/checkpoints/best_gru_gatcn_ipl.pt`
- **Training Metrics:** `experiments/01_prototype_ipl/results/training_metrics_ipl.json`
- **Loss Curves:** `experiments/01_prototype_ipl/results/training_curves_ipl.png`
- **Source Scripts:** `config.py`, `dataset.py`, `model.py`, `train.py`, `evaluate.py`

---

## 4. Key Takeaways & Transition to Full Goal
1. **Feasibility Confirmed:** Graph Attention and GRU sequence modeling run rapidly and stably on the M2 Mac without memory strain.
2. **Limitation Identified:** Evaluating IPL-only performance does not address the broader Indian Cricket Team (ICT) selection across Tests, ODIs, and T20Is against specific international opponents.
3. **Next Step (Experiment 2):**
   - Expand dataset ingestion to all formats (Tests, ODIs, T20Is, IPL, SMAT).
   - Filter and track the 1,628 Indian candidate player pool.
   - Extract the GAT Attention Weights as the Pairwise Synergy Matrix $S_{ij}$.
   - Connect the neural rating outputs to an Integer Linear Programming (ILP) Playing XI Optimizer.
