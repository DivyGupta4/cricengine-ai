import os
import sys
import json
import time
import copy
import argparse
import numpy as np
import torch
import torch.nn as nn
from torch_geometric.loader import DataLoader

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.dataset import load_v6_tables, fit_train_scalers, build_split_graphs
from src.model import BipartiteV6_GRU_GATCN, UncertaintyMultiTaskLoss
from src.metrics import compute_comprehensive_metrics


def set_seed(seed=42):
    torch.manual_seed(seed)
    np.random.seed(seed)


def evaluate_loader(model, loader, scaler_stats, device, criterion, loss_mode="fixed", loss_fn=None, lambdas=(1.0, 10.0, 0.5)):
    model.eval()
    total_loss, tr_l, tw_l, trat_l, total_nodes = 0.0, 0.0, 0.0, 0.0, 0
    pr_list, tr_list, pw_list, tw_list, prat_list, trat_list, fmt_list, ptrs = [], [], [], [], [], [], [], []
    offset = 0

    with torch.no_grad():
        for b in loader:
            b = b.to(device)
            x_ctx = getattr(b, "x_ctx", None)
            role_idx = getattr(b, "role_idx", None) if model.role_emb is not None else None
            edge_attr = getattr(b, "edge_attr", None)
            rat, pr, pw, _ = model(b.x_seq, b.format_idx, b.edge_index, x_ctx=x_ctx, role_idx=role_idx, edge_attr=edge_attr)

            tr, tw = b.y[:, 0], b.y[:, 1]
            trat = tr + tw + 0.3 * b.y[:, 2]

            if loss_mode == "uncertainty" and loss_fn is not None:
                loss, lr_i, lw_i, lrat_i = loss_fn(pr, tr, pw, tw, rat, trat)
            else:
                lr_i = criterion(pr, tr)
                lw_i = criterion(pw, tw)
                lrat_i = criterion(rat, trat)
                loss = lambdas[0] * lr_i + lambdas[1] * lw_i + lambdas[2] * lrat_i

            n = tr.size(0)
            total_loss += loss.item() * n
            tr_l += lr_i.item() * n
            tw_l += lw_i.item() * n
            trat_l += lrat_i.item() * n
            total_nodes += n

            # Unstandardize predictions & targets to real runs/wickets
            pr_raw = pr.cpu().numpy() * scaler_stats["y_runs_std"] + scaler_stats["y_runs_mean"]
            tr_raw = tr.cpu().numpy() * scaler_stats["y_runs_std"] + scaler_stats["y_runs_mean"]
            pw_raw = pw.cpu().numpy() * scaler_stats["y_wkts_std"] + scaler_stats["y_wkts_mean"]
            tw_raw = tw.cpu().numpy() * scaler_stats["y_wkts_std"] + scaler_stats["y_wkts_mean"]

            pr_list.append(pr_raw)
            tr_list.append(tr_raw)
            pw_list.append(pw_raw)
            tw_list.append(tw_raw)
            prat_list.append(rat.cpu().numpy())
            trat_list.append(trat.cpu().numpy())
            fmt_list.append(b.format_idx.cpu().numpy())

            # Reconstruct individual match slice pointers from PyG batch.ptr
            b_ptr = b.ptr.cpu().numpy()
            for g_i in range(len(b_ptr) - 1):
                ptrs.append((offset + int(b_ptr[g_i]), offset + int(b_ptr[g_i + 1])))
            offset += n

    preds = {"runs": np.concatenate(pr_list), "wkts": np.concatenate(pw_list), "rating": np.concatenate(prat_list)}
    trues = {"runs": np.concatenate(tr_list), "wkts": np.concatenate(tw_list), "rating": np.concatenate(trat_list)}
    fids = np.concatenate(fmt_list)
    metrics = compute_comprehensive_metrics(preds, trues, fids, ptrs)
    losses = {
        "total": total_loss / total_nodes,
        "runs": tr_l / total_nodes,
        "wkts": tw_l / total_nodes,
        "rating": trat_l / total_nodes,
    }
    return losses, metrics


def run_experiment(exp_id, pm_df, h2h_map, cfg, evaluate_test=False):
    set_seed(cfg.get("seed", 42))
    device = torch.device(Config.DEVICE)
    t_start = time.time()

    seq_cols = cfg["seq_cols"]
    ctx_cols = cfg["ctx_cols"]
    scaler_stats = fit_train_scalers(
        pm_df, seq_cols, ctx_cols,
        scaler_type=cfg.get("scaler_type", "standard"),
        train_end_year=cfg.get("train_end_year", 2022),
    )

    train_g, val_g, test_g = build_split_graphs(
        pm_df, h2h_map, scaler_stats,
        seq_len=cfg.get("seq_len", 5),
        use_h2h_edges=cfg.get("use_h2h_edges", False),
        history_mode=cfg.get("history_mode", "all_formats"),
        train_end_year=cfg.get("train_end_year", 2022),
        val_year=cfg.get("val_year", 2023),
    )

    bs = cfg.get("batch_size", 64)
    train_loader = DataLoader(train_g, batch_size=bs, shuffle=True)
    val_loader = DataLoader(val_g, batch_size=bs, shuffle=False)
    test_loader = DataLoader(test_g, batch_size=bs, shuffle=False) if evaluate_test else None

    model = BipartiteV6_GRU_GATCN(
        seq_input_dim=len(seq_cols),
        context_dim=len(ctx_cols),
        format_emb_dim=cfg.get("format_emb_dim", 32),
        role_emb_dim=cfg.get("role_emb_dim", 0),
        gru_hidden_dim=cfg.get("gru_hidden_dim", 128),
        gru_num_layers=cfg.get("gru_num_layers", 2),
        gru_dropout=cfg.get("dropout", 0.2),
        gat_hidden_dim=cfg.get("gat_hidden_dim", 128),
        gat_heads=cfg.get("gat_heads", 8),
        gat_dropout=cfg.get("dropout", 0.2),
        edge_dim=7 if cfg.get("use_h2h_edges", False) else 0,
    ).to(device)

    total_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    loss_mode = cfg.get("loss_mode", "fixed")
    loss_type = cfg.get("loss_type", "smooth_l1")
    huber_delta = cfg.get("huber_delta", 1.0)
    lambdas = cfg.get("lambdas", (1.0, 10.0, 0.5))

    criterion = nn.HuberLoss(delta=huber_delta) if loss_type == "huber" else nn.SmoothL1Loss()
    loss_fn = UncertaintyMultiTaskLoss(base_loss=loss_type, huber_delta=huber_delta).to(device) if loss_mode == "uncertainty" else None

    params = list(model.parameters()) + (list(loss_fn.parameters()) if loss_fn is not None else [])
    optimizer = torch.optim.AdamW(params, lr=cfg.get("lr", 8e-4), weight_decay=cfg.get("weight_decay", 1e-4))
    epochs = cfg.get("epochs", 25)
    sched_type = cfg.get("scheduler", "plateau")
    if sched_type == "cosine":
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-5)
    else:
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", factor=0.5, patience=4)

    os.makedirs(Config.CHECKPOINT_DIR, exist_ok=True)
    os.makedirs(Config.RESULTS_DIR, exist_ok=True)
    ckpt_path = os.path.join(Config.CHECKPOINT_DIR, f"{exp_id}.pt")

    best_val_score = float("inf")
    best_epoch = 0
    best_val_losses, best_val_metrics = None, None
    patience = cfg.get("patience", 8)
    no_imp = 0
    history = []

    print(f"\n{'='*76}\n  RUNNING {exp_id} | Params: {total_params:,d} | Seq={len(seq_cols)}x{cfg.get('seq_len',5)} ({cfg.get('history_mode','all_formats')}) | Ctx={len(ctx_cols)} | H2H={cfg.get('use_h2h_edges',False)} | Loss={loss_type}/{loss_mode}\n{'='*76}")

    for ep in range(1, epochs + 1):
        ep_t0 = time.time()
        model.train()
        tr_tot, tr_r, tr_w, tr_rat, tr_n = 0.0, 0.0, 0.0, 0.0, 0

        for b in train_loader:
            b = b.to(device)
            optimizer.zero_grad()
            x_ctx = getattr(b, "x_ctx", None)
            role_idx = getattr(b, "role_idx", None) if model.role_emb is not None else None
            edge_attr = getattr(b, "edge_attr", None)
            rat, pr, pw, _ = model(b.x_seq, b.format_idx, b.edge_index, x_ctx=x_ctx, role_idx=role_idx, edge_attr=edge_attr)

            tr, tw = b.y[:, 0], b.y[:, 1]
            trat = tr + tw + 0.3 * b.y[:, 2]
            if loss_fn is not None:
                loss, lr_i, lw_i, lrat_i = loss_fn(pr, tr, pw, tw, rat, trat)
            else:
                lr_i = criterion(pr, tr)
                lw_i = criterion(pw, tw)
                lrat_i = criterion(rat, trat)
                loss = lambdas[0] * lr_i + lambdas[1] * lw_i + lambdas[2] * lrat_i

            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, cfg.get("grad_clip", 1.0))
            optimizer.step()

            n = tr.size(0)
            tr_tot += loss.item() * n
            tr_r += lr_i.item() * n
            tr_w += lw_i.item() * n
            tr_rat += lrat_i.item() * n
            tr_n += n

        val_losses, val_metrics = evaluate_loader(model, val_loader, scaler_stats, device, criterion, loss_mode, loss_fn, lambdas)
        if sched_type == "cosine":
            scheduler.step()
        else:
            scheduler.step(val_losses["total"])

        # Select best model on unweighted Val (Runs MAE/std + Wkts MAE/std) so different loss scales remain comparable!
        ov = val_metrics["Overall"]
        val_select_score = ov["runs_mae"] / scaler_stats["y_runs_std"] + 2.0 * (ov["wkts_mae"] / scaler_stats["y_wkts_std"])
        history.append({
            "epoch": ep,
            "train_loss": tr_tot / tr_n,
            "val_loss": val_losses["total"],
            "val_runs_mae": ov["runs_mae"],
            "val_wkts_mae": ov["wkts_mae"],
            "val_ndcg11": ov["match_ndcg_at_11"],
            "val_spearman": ov["match_rank_spearman"],
            "sec": round(time.time() - ep_t0, 2),
        })

        if val_select_score < best_val_score:
            best_val_score = val_select_score
            best_epoch = ep
            best_val_losses = val_losses
            best_val_metrics = val_metrics
            no_imp = 0
            torch.save({
                "exp_id": exp_id,
                "epoch": ep,
                "cfg": cfg,
                "total_params": total_params,
                "model_state_dict": copy.deepcopy(model.state_dict()),
                "scaler_stats": scaler_stats,
                "val_metrics": val_metrics,
            }, ckpt_path)
        else:
            no_imp += 1

        if ep == 1 or ep % 5 == 0 or no_imp == 0:
            print(f"  Ep {ep:02d}/{epochs} ({history[-1]['sec']:4.1f}s) | TrLoss={tr_tot/tr_n:.3f} | ValLoss={val_losses['total']:.3f} | Val RunsMAE={ov['runs_mae']:.2f} (±10r:{ov['runs_acc_pm10']:.1f}%) | WktsMAE={ov['wkts_mae']:.3f} | NDCG@11={ov['match_ndcg_at_11']:.3f} | Top11={ov['match_top11_overlap_pct']:.1f}%{' [*]' if no_imp==0 else ''}")

        if no_imp >= patience:
            print(f"  -> Early stopped at epoch {ep} (Best epoch {best_epoch})")
            break

    res = {
        "exp_id": exp_id,
        "total_params": total_params,
        "best_epoch": best_epoch,
        "best_val_score": best_val_score,
        "best_val_losses": best_val_losses,
        "val_metrics": best_val_metrics,
        "history": history,
        "train_seconds": round(time.time() - t_start, 1),
        "ckpt_path": ckpt_path,
    }

    if evaluate_test and test_loader is not None:
        ck = torch.load(ckpt_path, map_location=device, weights_only=False)
        model.load_state_dict(ck["model_state_dict"])
        _, test_metrics = evaluate_loader(model, test_loader, scaler_stats, device, criterion, loss_mode, loss_fn, lambdas)
        res["test_metrics"] = test_metrics
        tov = test_metrics["Overall"]
        print(f"  [FINAL UNTOUCHED TEST 2024-2026] RunsMAE={tov['runs_mae']:.2f} (r={tov['runs_pearson_r']:.3f}, ±10r:{tov['runs_acc_pm10']:.1f}%) | WktsMAE={tov['wkts_mae']:.3f} (r={tov['wkts_pearson_r']:.3f}, ±0.5w:{tov['wkts_acc_pm05']:.1f}%) | Top11={tov['match_top11_overlap_pct']:.1f}% | NDCG@11={tov['match_ndcg_at_11']:.3f}")

    with open(os.path.join(Config.RESULTS_DIR, f"{exp_id}.json"), "w") as f:
        json.dump(res, f, indent=2)
    return res


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["features", "h2h_and_losses", "tune", "all"], default="h2h_and_losses")
    args = parser.parse_args()

    pm_df, h2h_map = load_v6_tables()

    if args.stage in ["features", "all"]:
        feature_suite = [
            ("E6_0_baseline_15", dict(seq_cols=Config.BASE_15_COLS, ctx_cols=[], seq_len=5, use_h2h_edges=False, history_mode="all_formats", role_emb_dim=0, scaler_type="standard", loss_type="smooth_l1", loss_mode="fixed", epochs=18, patience=6)),
            ("E6_1_plus_ratings_ctx", dict(seq_cols=Config.BASE_15_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=5, use_h2h_edges=False, history_mode="all_formats", role_emb_dim=16, scaler_type="standard", loss_type="smooth_l1", loss_mode="fixed", epochs=18, patience=6)),
            ("E6_2_plus_seq42_phases", dict(seq_cols=Config.SEQ_FEATURE_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=5, use_h2h_edges=False, history_mode="all_formats", role_emb_dim=16, scaler_type="standard", loss_type="smooth_l1", loss_mode="fixed", epochs=18, patience=6)),
            ("E6_3_seq10_hybrid", dict(seq_cols=Config.SEQ_FEATURE_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=10, use_h2h_edges=False, history_mode="hybrid", role_emb_dim=16, scaler_type="standard", loss_type="smooth_l1", loss_mode="fixed", epochs=18, patience=6)),
            ("E6_3b_seq15_hybrid", dict(seq_cols=Config.SEQ_FEATURE_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=15, use_h2h_edges=False, history_mode="hybrid", role_emb_dim=16, scaler_type="standard", loss_type="smooth_l1", loss_mode="fixed", epochs=18, patience=6)),
        ]
        summary = {}
        for eid, cfg in feature_suite:
            r = run_experiment(eid, pm_df, h2h_map, cfg, evaluate_test=False)
            summary[eid] = {"val_overall": r["val_metrics"]["Overall"], "best_epoch": r["best_epoch"], "params": r["total_params"], "sec": r["train_seconds"]}
        with open(os.path.join(Config.RESULTS_DIR, "ablation_features_summary.json"), "w") as f:
            json.dump(summary, f, indent=2)

    if args.stage in ["h2h_and_losses", "all"]:
        loss_suite = [
            ("E6_4_h2h_clean", dict(seq_cols=Config.SEQ_FEATURE_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=15, use_h2h_edges=True, history_mode="hybrid", role_emb_dim=16, scaler_type="standard", loss_type="smooth_l1", loss_mode="fixed", lambdas=(1.0, 10.0, 0.5), epochs=18, patience=6)),
            ("E6_5a_huber_uncertainty", dict(seq_cols=Config.SEQ_FEATURE_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=15, use_h2h_edges=True, history_mode="hybrid", role_emb_dim=16, scaler_type="standard", loss_type="huber", huber_delta=1.0, loss_mode="uncertainty", epochs=18, patience=6)),
            ("E6_5b_huber_fixed", dict(seq_cols=Config.SEQ_FEATURE_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=15, use_h2h_edges=True, history_mode="hybrid", role_emb_dim=16, scaler_type="standard", loss_type="huber", huber_delta=0.75, loss_mode="fixed", lambdas=(1.0, 8.0, 0.5), epochs=18, patience=6)),
            ("E6_5c_robust_scaler", dict(seq_cols=Config.SEQ_FEATURE_COLS, ctx_cols=Config.PREMATCH_CONTEXT_COLS, seq_len=15, use_h2h_edges=True, history_mode="hybrid", role_emb_dim=16, scaler_type="robust", loss_type="huber", huber_delta=1.0, loss_mode="uncertainty", epochs=18, patience=6)),
        ]
        summary_l = {}
        for eid, cfg in loss_suite:
            r = run_experiment(eid, pm_df, h2h_map, cfg, evaluate_test=False)
            summary_l[eid] = {"val_overall": r["val_metrics"]["Overall"], "val_by_fmt": {k: r["val_metrics"][k] for k in ["Test", "ODI", "T20"] if k in r["val_metrics"]}, "best_epoch": r["best_epoch"], "params": r["total_params"], "sec": r["train_seconds"]}
        with open(os.path.join(Config.RESULTS_DIR, "ablation_h2h_losses_summary.json"), "w") as f:
            json.dump(summary_l, f, indent=2)


if __name__ == "__main__":
    main()
