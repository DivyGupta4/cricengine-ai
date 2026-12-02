import os
import sys
import json
import time
import argparse
import numpy as np
import torch

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.dataset import load_v6_tables, fit_train_scalers, build_split_graphs
from src.model import BipartiteV6_GRU_GATCN
from run_ablations import run_experiment


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=["tune", "rolling_and_ensemble", "all"], default="tune")
    args = parser.parse_args()

    pm_df, h2h_map = load_v6_tables()
    base_cfg = dict(
        seq_cols=Config.SEQ_FEATURE_COLS,
        ctx_cols=Config.PREMATCH_CONTEXT_COLS,
        seq_len=15,
        use_h2h_edges=True,
        history_mode="hybrid",
        role_emb_dim=16,
        scaler_type="robust",
        loss_type="huber",
        huber_delta=0.75,
        loss_mode="fixed",
        lambdas=(1.0, 8.0, 0.5),
        lr=8e-4,
        weight_decay=1e-4,
        dropout=0.2,
        gru_hidden_dim=128,
        gru_num_layers=2,
        gat_hidden_dim=128,
        gat_heads=8,
        batch_size=64,
        scheduler="plateau",
        epochs=20,
        patience=6,
    )

    tune_path = os.path.join(Config.RESULTS_DIR, "tuning_summary.json")

    if args.phase in ["tune", "all"]:
        # Staged controlled hyperparameter sweep (1 change per block on 2023 Validation)
        sweep = [
            ("T1_lr3e4_fixed", dict(base_cfg, lr=3e-4)),
            ("T2_lr5e4_fixed", dict(base_cfg, lr=5e-4)),
            ("T3_lr5e4_drop010", dict(base_cfg, lr=5e-4, dropout=0.10)),
            ("T4_lr5e4_cosine", dict(base_cfg, lr=5e-4, dropout=0.10, scheduler="cosine")),
            ("T5_cap96_4heads", dict(base_cfg, lr=5e-4, dropout=0.10, gru_hidden_dim=96, gat_hidden_dim=96, gat_heads=4)),
            ("T6_cap160_8heads", dict(base_cfg, lr=5e-4, dropout=0.15, gru_hidden_dim=160, gat_hidden_dim=128, gat_heads=8)),
            ("T7_std_lr5e4_drop01", dict(base_cfg, scaler_type="standard", lr=5e-4, dropout=0.10, scheduler="cosine")),
        ]
        tune_res = {}
        best_eid, best_score = None, float("inf")
        for eid, cfg in sweep:
            r = run_experiment(eid, pm_df, h2h_map, cfg, evaluate_test=False)
            ov = r["val_metrics"]["Overall"]
            # Composite validation score balancing Runs MAE, Wkts MAE, and Ranking NDCG@11
            score = r["best_val_score"] - 0.10 * ov["match_ndcg_at_11"]
            tune_res[eid] = {
                "cfg": {k: (v if isinstance(v, (int, float, str, bool)) else list(v) if isinstance(v, tuple) else len(v)) for k, v in cfg.items()},
                "composite_score": score,
                "raw_val_score": r["best_val_score"],
                "val_overall": ov,
                "best_epoch": r["best_epoch"],
                "params": r["total_params"],
            }
            if score < best_score:
                best_score = score
                best_eid = eid

        out = {"best_eid": best_eid, "best_score": best_score, "results": tune_res}
        with open(tune_path, "w") as f:
            json.dump(out, f, indent=2)
        print(f"\n>>> STAGED TUNING WINNER ON 2023 VALIDATION: {best_eid} (score={best_score:.4f})")

    if args.phase in ["rolling_and_ensemble", "all"]:
        with open(tune_path, "r") as f:
            td = json.load(f)
        best_eid = td["best_eid"]
        # Reconstruct exact winning config
        sweep_map = {
            "T1_lr3e4_fixed": dict(base_cfg, lr=3e-4),
            "T2_lr5e4_fixed": dict(base_cfg, lr=5e-4),
            "T3_lr5e4_drop010": dict(base_cfg, lr=5e-4, dropout=0.10),
            "T4_lr5e4_cosine": dict(base_cfg, lr=5e-4, dropout=0.10, scheduler="cosine"),
            "T5_cap96_4heads": dict(base_cfg, lr=5e-4, dropout=0.10, gru_hidden_dim=96, gat_hidden_dim=96, gat_heads=4),
            "T6_cap160_8heads": dict(base_cfg, lr=5e-4, dropout=0.15, gru_hidden_dim=160, gat_hidden_dim=128, gat_heads=8),
            "T7_std_lr5e4_drop01": dict(base_cfg, scaler_type="standard", lr=5e-4, dropout=0.10, scheduler="cosine"),
        }
        win_cfg = dict(sweep_map[best_eid])

        # 1. Rolling-Origin Validation Folds (2019, 2020, 2021, 2022)
        print("\n>>> RUNNING 4 ROLLING-ORIGIN VALIDATION FOLDS (STRICT TRAIN-ONLY PREPROCESSING PER FOLD)")
        rolling_res = {}
        for val_yr in [2019, 2020, 2021, 2022]:
            f_cfg = dict(win_cfg, train_end_year=val_yr - 1, val_year=val_yr, epochs=18, patience=6)
            r = run_experiment(f"ROLL_val_{val_yr}", pm_df, h2h_map, f_cfg, evaluate_test=False)
            rolling_res[str(val_yr)] = r["val_metrics"]["Overall"]
        with open(os.path.join(Config.RESULTS_DIR, "rolling_validation_summary.json"), "w") as f:
            json.dump(rolling_res, f, indent=2)

        # 2. Final 3-Seed Exp 6 Ensemble (Trained on <2023, Validated on 2023, Evaluated on untouched 2024-2026 Test!)
        print(f"\n>>> TRAINING FINAL 3-SEED EXP 6 ENSEMBLE ({best_eid}) + EVALUATING UNTOUCHED 2024-2026 TEST")
        final_cfg = dict(win_cfg, epochs=28, patience=8)
        for seed in [42, 101, 2026]:
            s_cfg = dict(final_cfg, seed=seed)
            run_experiment(f"FINAL_EXP6_seed_{seed}", pm_df, h2h_map, s_cfg, evaluate_test=True)

        # Also evaluate clean E6_0 baseline once on untouched 2024-2026 Test for strict apples-to-apples report
        b_cfg = dict(seq_cols=Config.BASE_15_COLS, ctx_cols=[], seq_len=5, use_h2h_edges=False, history_mode="all_formats", role_emb_dim=0, scaler_type="standard", loss_type="smooth_l1", loss_mode="fixed", epochs=25, patience=8, seed=42)
        run_experiment("FINAL_E6_0_baseline_test", pm_df, h2h_map, b_cfg, evaluate_test=True)


if __name__ == "__main__":
    main()
