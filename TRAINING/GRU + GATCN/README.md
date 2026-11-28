# CricEngine AI — Training Workspace (`GRU + GATCN`)

This folder contains all training prototypes, multi-format team selection pipelines, trained checkpoints, benchmark evaluations, visualizations, and technical reports for the **GRU + GATCN + MILP** track.

## Structure
- `train.py`, `evaluate.py`, `src/`, `checkpoints/`, `results/` — Initial standalone prototype files
- `experiments/01_prototype_ipl/` — Experiment 1: IPL 20-player graph prototype (10 epochs)
- `experiments/02_india_playing_xi_optimizer/` — Experiment 2: Multi-format GRU + GATCN + SciPy MILP Playing XI prototype
- `experiments/03_full_scale_training/` — Experiment 3: Full-scale training (<2023 train, 2023 val, 2024–2026 test; 100 epochs max, early stopping at Epoch 21)
- `experiments/04_india_winloss_availability_optimizer/` — Experiment 4: India Win/Loss stratification & point-in-time availability/squad benchmark across 130 India matches (2024–2026), including `CRICENGINE_AI_TECHNICAL_REPORT.pdf`

## Running from Inside the Repository
The experiment `Config` files expect `data/` to resolve to the repository's curated data lake (`repo/data/datalake`). From inside `TRAINING/GRU + GATCN/`, create a local symlink before running scripts:
```bash
ln -s ../../data/datalake data
```
