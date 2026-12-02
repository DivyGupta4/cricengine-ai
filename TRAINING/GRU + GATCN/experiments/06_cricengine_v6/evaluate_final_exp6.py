import os
import sys
import json
import torch
import duckdb
import numpy as np
import pandas as pd
from torch_geometric.loader import DataLoader
from torch_geometric.data import Data
from scipy.stats import spearmanr

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.dataset import load_v6_tables, build_split_graphs
from src.model import BipartiteV6_GRU_GATCN
from src.metrics import compute_comprehensive_metrics
from src.india_pool import IndiaPlayerPool
from src.optimizer import PlayingXIOptimizer


def load_ckpt_model(ckpt_path, device):
    ck = torch.load(ckpt_path, map_location=device, weights_only=False)
    cfg = ck["cfg"]
    mdl = BipartiteV6_GRU_GATCN(
        seq_input_dim=len(cfg["seq_cols"]),
        context_dim=len(cfg["ctx_cols"]),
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
    mdl.load_state_dict(ck["model_state_dict"])
    mdl.eval()
    return mdl, ck


def predict_loader(model, loader, sc, device):
    pr_l, tr_l, pw_l, tw_l, rat_l, trat_l, fmt_l, ptrs = [], [], [], [], [], [], [], []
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

            pr_l.append(pr.cpu().numpy() * sc["y_runs_std"] + sc["y_runs_mean"])
            tr_l.append(tr.cpu().numpy() * sc["y_runs_std"] + sc["y_runs_mean"])
            pw_l.append(pw.cpu().numpy() * sc["y_wkts_std"] + sc["y_wkts_mean"])
            tw_l.append(tw.cpu().numpy() * sc["y_wkts_std"] + sc["y_wkts_mean"])
            rat_l.append(rat.cpu().numpy())
            trat_l.append(trat.cpu().numpy())
            fmt_l.append(b.format_idx.cpu().numpy())
            b_ptr = b.ptr.cpu().numpy()
            for gi in range(len(b_ptr) - 1):
                ptrs.append((offset + int(b_ptr[gi]), offset + int(b_ptr[gi + 1])))
            offset += tr.size(0)

    return (
        {"runs": np.concatenate(pr_l), "wkts": np.concatenate(pw_l), "rating": np.concatenate(rat_l)},
        {"runs": np.concatenate(tr_l), "wkts": np.concatenate(tw_l), "rating": np.concatenate(trat_l)},
        np.concatenate(fmt_l),
        ptrs,
    )


def main():
    device = torch.device(Config.DEVICE)
    pm_df, h2h_map = load_v6_tables()

    # 1. Load 3-Seed Ensemble & Baseline Checkpoints
    seed_ckpts = [os.path.join(Config.CHECKPOINT_DIR, f"FINAL_EXP6_seed_{s}.pt") for s in [42, 101, 2026]]
    models_sc = [load_ckpt_model(p, device) for p in seed_ckpts]
    cfg0 = models_sc[0][1]["cfg"]
    sc0 = models_sc[0][1]["scaler_stats"]

    _, _, test_g = build_split_graphs(
        pm_df, h2h_map, sc0,
        seq_len=cfg0.get("seq_len", 15),
        use_h2h_edges=cfg0.get("use_h2h_edges", True),
        history_mode=cfg0.get("history_mode", "hybrid"),
    )
    test_loader = DataLoader(test_g, batch_size=64, shuffle=False)

    seed_preds = []
    trues, fids, ptrs = None, None, None
    for mdl, ck in models_sc:
        p_dict, trues, fids, ptrs = predict_loader(mdl, test_loader, ck["scaler_stats"], device)
        seed_preds.append(p_dict)

    ens_pred = {
        "runs": np.mean([d["runs"] for d in seed_preds], axis=0),
        "wkts": np.mean([d["wkts"] for d in seed_preds], axis=0),
        "rating": np.mean([d["rating"] for d in seed_preds], axis=0),
    }
    ens_std_runs = np.std([d["runs"] for d in seed_preds], axis=0)
    ens_std_wkts = np.std([d["wkts"] for d in seed_preds], axis=0)

    ens_metrics = compute_comprehensive_metrics(ens_pred, trues, fids, ptrs)
    single_metrics = compute_comprehensive_metrics(seed_preds[0], trues, fids, ptrs)

    # Compare against clean E6_0 Baseline Test
    base_mdl, base_ck = load_ckpt_model(os.path.join(Config.CHECKPOINT_DIR, "FINAL_E6_0_baseline_test.pt"), device)
    _, _, base_test_g = build_split_graphs(pm_df, h2h_map, base_ck["scaler_stats"], seq_len=5, use_h2h_edges=False, history_mode="all_formats")
    bp, btr, bf, bptr = predict_loader(base_mdl, DataLoader(base_test_g, batch_size=64, shuffle=False), base_ck["scaler_stats"], device)
    base_metrics = compute_comprehensive_metrics(bp, btr, bf, bptr)

    # 2. Player Group Generalization (History Depth & Inactivity) on Test Set (year >= 2024)
    test_pm = pm_df[(pm_df["year"] >= 2024)].copy().reset_index(drop=True)
    # Filter to matches >= 14 players matching build_split_graphs order
    valid_mids = set(g.match_id for g in test_g)
    test_pm = test_pm[test_pm["match_id"].isin(valid_mids)].reset_index(drop=True)
    test_pm["pred_runs"] = ens_pred["runs"]
    test_pm["true_runs"] = trues["runs"]
    test_pm["err_runs"] = np.abs(test_pm["pred_runs"] - test_pm["true_runs"])
    test_pm["pred_wkts"] = ens_pred["wkts"]
    test_pm["true_wkts"] = trues["wkts"]
    test_pm["err_wkts"] = np.abs(test_pm["pred_wkts"] - test_pm["true_wkts"])
    test_pm["std_runs"] = ens_std_runs

    subgroups = {}
    for label, cond in [
        ("exp_high_20plus", test_pm["pre_obs_count"] >= 20),
        ("exp_mid_5_to_19", (test_pm["pre_obs_count"] >= 5) & (test_pm["pre_obs_count"] < 20)),
        ("exp_low_1_to_4", (test_pm["pre_obs_count"] >= 1) & (test_pm["pre_obs_count"] < 5)),
        ("debutant_0_hist", test_pm["pre_obs_count"] < 1),
        ("layoff_90plus_days", test_pm["days_since_last_match_log"] >= np.log1p(90.0)),
    ]:
        sub = test_pm[cond]
        subgroups[label] = {
            "n_rows": int(len(sub)),
            "runs_mae": float(sub["err_runs"].mean()),
            "wkts_mae": float(sub["err_wkts"].mean()),
            "mean_ensemble_std_runs": float(sub["std_runs"].mean()),
        }

    # Residual-calibrated 90% prediction interval using 2023 val residual scale
    val_g_list = build_split_graphs(pm_df, h2h_map, sc0, seq_len=cfg0.get("seq_len", 15), use_h2h_edges=True, history_mode=cfg0.get("history_mode", "hybrid"))[1]
    vp_s = [predict_loader(mdl, DataLoader(val_g_list, batch_size=64, shuffle=False), ck["scaler_stats"], device) for mdl, ck in models_sc]
    val_ens_r = np.mean([d[0]["runs"] for d in vp_s], axis=0)
    val_abs_r = np.abs(val_ens_r - vp_s[0][1]["runs"])
    q90_res = float(np.percentile(val_abs_r, 90))
    cov90 = float((test_pm["err_runs"] <= q90_res).mean() * 100.0)
    std_err_corr = float(spearmanr(ens_std_runs, test_pm["err_runs"].values)[0])

    uncertainty_diag = {
        "mean_3seed_std_runs": float(ens_std_runs.mean()),
        "mean_3seed_std_wkts": float(ens_std_wkts.mean()),
        "ensemble_std_vs_abs_err_spearman": std_err_corr,
        "conformal_90pct_halfwidth_runs": q90_res,
        "empirical_test_90pct_coverage_pct": cov90,
    }

    # 3. Stage 2 Selection Quality & Synergy Ablation (130 India International Fixtures, 2024-2026)
    pool = IndiaPlayerPool()
    all_india = pool.get_all_india_eligible(min_career_matches=5)
    active_all = pool.get_active_india_pool(active_india_since="2021-01-01", min_india_matches=1)
    role_quotas = {"BATTER": 10, "WICKETKEEPER": 4, "ALLROUNDER": 7, "PACE_BOWLER": 9, "SPIN_BOWLER": 6}
    cand_active = pd.concat([active_all[active_all["tactical_role"] == r].head(q) for r, q in role_quotas.items()]).drop_duplicates("player_id").reset_index(drop=True)

    con = duckdb.connect(Config.CANONICAL_DB_PATH, read_only=True)
    matches_df = con.execute(f"""
        WITH match_starting_xi AS (
            SELECT match_id, match_format, start_date, opposition_team, list(player_id) as actual_xi_ids
            FROM read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}')
            WHERE team_name = 'India' AND year >= 2024
            GROUP BY match_id, match_format, start_date, opposition_team
            HAVING COUNT(DISTINCT player_id) = 11
        ),
        series_squads AS (
            SELECT m1.match_id, list(DISTINCT p2.player_id) as series_squad_ids
            FROM match_starting_xi m1
            JOIN dim_match m2 ON m1.match_format = m2.match_format AND abs(date_diff('day', m1.start_date, m2.start_date)) <= 35
            JOIN fact_match_participation p2 ON m2.match_id = p2.match_id AND p2.team_name = 'India'
            GROUP BY m1.match_id
        ),
        opp_starting_xi AS (
            SELECT match_id, list(player_id) as opp_xi_ids
            FROM read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}')
            WHERE team_name != 'India' AND year >= 2024
            GROUP BY match_id
        )
        SELECT m.match_id, m.match_format, m.start_date, m.opposition_team,
               CASE WHEN c.outcome_winner = 'India' THEN 'WIN'
                    WHEN c.outcome_winner IS NOT NULL AND c.outcome_winner != 'India' AND c.outcome_result IS NULL THEN 'LOSS'
                    ELSE 'OTHER' END as outcome_cat,
               m.actual_xi_ids, s.series_squad_ids, o.opp_xi_ids
        FROM match_starting_xi m
        LEFT JOIN dim_match_context c ON m.match_id = c.match_id
        LEFT JOIN series_squads s ON m.match_id = s.match_id
        LEFT JOIN opp_starting_xi o ON m.match_id = o.match_id
        ORDER BY m.start_date ASC
    """).df()
    con.close()

    # Pre-index player v6 rows strictly by player_id -> (dates, x_seq_norm, x_ctx_norm, role_idx)
    seq_cols = cfg0["seq_cols"]
    ctx_cols = cfg0["ctx_cols"]
    seq_len = cfg0.get("seq_len", 15)
    pm_seq_norm = ((pm_df[seq_cols].values.astype(np.float32) - sc0["seq_center"]) / sc0["seq_scale"]).astype(np.float32)
    pm_ctx_norm = ((pm_df[ctx_cols].values.astype(np.float32) - sc0["ctx_center"]) / sc0["ctx_scale"]).astype(np.float32)
    if sc0["scaler_type"] == "robust":
        pm_seq_norm = np.clip(pm_seq_norm, -10.0, 10.0)
        pm_ctx_norm = np.clip(pm_ctx_norm, -10.0, 10.0)

    pm_df["_idx"] = np.arange(len(pm_df))
    p_lookup = {}
    for pid, grp in pm_df.groupby("player_id", sort=False):
        p_lookup[pid] = (
            grp["start_date_str"].to_numpy(dtype=str),
            grp["format_idx"].to_numpy(dtype=np.int64),
            pm_seq_norm[grp["_idx"].values],
            pm_ctx_norm[grp["_idx"].values],
            grp["role_idx"].to_numpy(dtype=np.int64),
        )

    # Pre-index per-player latest pre-match context fallback when candidate wasn't in match_v6
    def build_cand_graph(cand_df, opp_pids, fmt, mdate, mid):
        N_ind = len(cand_df)
        opp_list = list(opp_pids) if opp_pids is not None else []
        all_pids = list(cand_df["player_id"].values) + opp_list
        N_tot = len(all_pids)
        fmt_id = Config.FORMAT_MAP.get(fmt, 2)

        seqs = np.zeros((N_tot, seq_len, len(seq_cols)), dtype=np.float32)
        ctxs = np.zeros((N_tot, len(ctx_cols)), dtype=np.float32)
        r_idx = np.zeros(N_tot, dtype=np.int64)

        for k, pid in enumerate(all_pids):
            if pid not in p_lookup:
                continue
            ds, fids, sq, cx, rls = p_lookup[pid]
            idx = np.searchsorted(ds, mdate, side="left")
            if idx > 0:
                if cfg0.get("history_mode") == "hybrid":
                    ha = sq[:idx]
                    hf = sq[:idx][fids[:idx] == fmt_id]
                    sf = hf[-(seq_len // 2):] if len(hf) > 0 else np.empty((0, len(seq_cols)), dtype=np.float32)
                    sa = ha[-(seq_len - len(sf)):]
                    comb = np.vstack([sa, sf]) if len(sf) > 0 else sa
                else:
                    comb = sq[max(0, idx - seq_len):idx]
                seqs[k, seq_len - len(comb):] = comb
                # Use target match's true pre-match context if player in match, else latest prior snapshot before mdate
                ctxs[k] = cx[idx - 1]
                r_idx[k] = rls[idx - 1]

        # Opponent-only bipartite edges + explicit self-loops
        src_o = np.repeat(np.arange(N_ind), len(opp_list))
        dst_o = np.tile(np.arange(N_ind, N_tot), N_ind)
        src = np.concatenate([src_o, dst_o])
        dst = np.concatenate([dst_o, src_o])
        s_idx = np.arange(N_tot)
        all_s = np.concatenate([src, s_idx])
        all_d = np.concatenate([dst, s_idx])
        e_attr = np.zeros((len(all_s), 7), dtype=np.float32)
        for ek in range(len(src)):
            u_p, v_p = all_pids[src[ek]], all_pids[dst[ek]]
            hb = h2h_map.get((mid, u_p, v_p))
            hw = h2h_map.get((mid, v_p, u_p))
            if hb is not None:
                e_attr[ek, 1], e_attr[ek, 2], e_attr[ek, 3:7] = 1.0, 1.0, hb
            elif hw is not None:
                e_attr[ek, 1], e_attr[ek, 2], e_attr[ek, 3:7] = 1.0, 0.0, hw
            else:
                e_attr[ek, 4] = 100.0
        e_attr[:, 4] = (e_attr[:, 4] - 100.0) / 50.0
        e_attr[len(src):, 0] = 1.0

        return (
            torch.tensor(seqs, device=device),
            torch.full((N_tot,), fmt_id, dtype=torch.long, device=device),
            torch.tensor(np.stack([all_s, all_d]), dtype=torch.long, device=device),
            torch.tensor(ctxs, device=device),
            torch.tensor(r_idx, dtype=torch.long, device=device),
            torch.tensor(e_attr, device=device),
        )

    def score_and_select(cand_df, opp_pids, fmt, mdate, mid, target_size):
        N_ind = len(cand_df)
        if N_ind < target_size:
            return {"top_k": set(), "milp_nosyn": set(), "milp_syn": set()}
        x_s, f_t, e_i, x_c, r_t, e_a = build_cand_graph(cand_df, opp_pids, fmt, mdate, mid)

        vals_all, embs_all = [], []
        with torch.no_grad():
            for mdl, ck in models_sc:
                sci = ck["scaler_stats"]
                rat, pr_z, pw_z, emb = mdl(x_s, f_t, e_i, x_ctx=x_c, role_idx=r_t, edge_attr=e_a)
                pr_r = pr_z[:N_ind].cpu().numpy() * sci["y_runs_std"] + sci["y_runs_mean"]
                pw_r = pw_z[:N_ind].cpu().numpy() * sci["y_wkts_std"] + sci["y_wkts_mean"]
                vals_all.append(0.5 * (pr_r + 20.0 * pw_r) + 0.5 * (rat[:N_ind].cpu().numpy() * 20.0))
                embs_all.append(emb[:N_ind])

        raw_val = np.mean(vals_all, axis=0)
        ratings = 50.0 + (raw_val - raw_val.min()) / (raw_val.max() - raw_val.min() + 1e-6) * 45.0
        mean_emb = torch.mean(torch.stack(embs_all, dim=0), dim=0)
        lhb = torch.tensor(cand_df["is_lhb"].values, device=device)
        bc = [{"PACE": 1, "SPIN": 2, "NONE": 0}.get(c, 0) for c in cand_df["bowling_class"].values]
        S = models_sc[0][0].extract_synergy_matrix(mean_emb, lhb, bc).cpu().numpy()

        top_k = set(cand_df.iloc[np.argsort(-ratings)[:target_size]]["player_id"].values)
        r_nosyn = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=0.0).solve(format_name=fmt, target_size=target_size)
        r_syn = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=0.35).solve(format_name=fmt, target_size=target_size)
        return {
            "top_k": top_k,
            "milp_nosyn": set(r_nosyn["selected_xi"]["player_id"].values) if r_nosyn else set(),
            "milp_syn": set(r_syn["selected_xi"]["player_id"].values) if r_syn else set(),
        }

    records = []
    for _, row in matches_df.iterrows():
        fmt = row["match_format"]
        s_date = str(row["start_date"])[:10]
        mid = row["match_id"]
        actual_xi = set(row["actual_xi_ids"])
        sq_ids = (set(row["series_squad_ids"]) if row["series_squad_ids"] is not None else set()).union(actual_xi)
        denom_sq = float(min(15, max(len(sq_ids), 11)))
        opp_xi = row["opp_xi_ids"]

        resA = score_and_select(cand_active, opp_xi, fmt, s_date, mid, 15)
        cand_inj = cand_active[cand_active.apply(lambda r: pool.is_player_available(r["canonical_name"], s_date, fmt), axis=1)].copy().reset_index(drop=True)
        resC = score_and_select(cand_inj, opp_xi, fmt, s_date, mid, 15)
        cand_sq = all_india[all_india["player_id"].isin(sq_ids)].copy().reset_index(drop=True)
        resB = score_and_select(cand_sq, opp_xi, fmt, s_date, mid, 11)

        records.append({
            "match_id": mid, "format": fmt, "outcome": row["outcome_cat"],
            "set_a_sq_pct": len(resA["milp_syn"] & sq_ids) / denom_sq * 100.0,
            "set_a_xi_cov": len(resA["milp_syn"] & actual_xi) / 11.0 * 100.0,
            "set_c_sq_pct": len(resC["milp_syn"] & sq_ids) / denom_sq * 100.0,
            "set_c_xi_cov": len(resC["milp_syn"] & actual_xi) / 11.0 * 100.0,
            "set_b_topk": len(resB["top_k"] & actual_xi) / 11.0 * 100.0,
            "set_b_nosyn": len(resB["milp_nosyn"] & actual_xi) / 11.0 * 100.0,
            "set_b_syn": len(resB["milp_syn"] & actual_xi) / 11.0 * 100.0,
        })

    df_sel = pd.DataFrame(records)
    sel_summary = {
        "n_india_matches": int(len(df_sel)),
        "overall": {
            "set_a_mean": float(df_sel["set_a_sq_pct"].mean()), "set_a_std": float(df_sel["set_a_sq_pct"].std(ddof=1)), "set_a_xi_cov": float(df_sel["set_a_xi_cov"].mean()),
            "set_c_mean": float(df_sel["set_c_sq_pct"].mean()), "set_c_std": float(df_sel["set_c_sq_pct"].std(ddof=1)), "set_c_xi_cov": float(df_sel["set_c_xi_cov"].mean()),
            "set_b_topk_mean": float(df_sel["set_b_topk"].mean()), "set_b_topk_std": float(df_sel["set_b_topk"].std(ddof=1)),
            "set_b_nosyn_mean": float(df_sel["set_b_nosyn"].mean()), "set_b_nosyn_std": float(df_sel["set_b_nosyn"].std(ddof=1)),
            "set_b_syn_mean": float(df_sel["set_b_syn"].mean()), "set_b_syn_std": float(df_sel["set_b_syn"].std(ddof=1)),
        },
        "by_format": {},
    }
    for fmt in ["Test", "ODI", "T20"]:
        sub = df_sel[df_sel["format"] == fmt]
        w = sub[sub["outcome"] == "WIN"]
        l = sub[sub["outcome"] == "LOSS"]
        sel_summary["by_format"][fmt] = {
            "n": int(len(sub)),
            "set_a_mean": float(sub["set_a_sq_pct"].mean()), "set_a_std": float(sub["set_a_sq_pct"].std(ddof=1)),
            "set_c_mean": float(sub["set_c_sq_pct"].mean()), "set_c_std": float(sub["set_c_sq_pct"].std(ddof=1)),
            "set_b_topk": float(sub["set_b_topk"].mean()),
            "set_b_nosyn": float(sub["set_b_nosyn"].mean()),
            "set_b_syn_mean": float(sub["set_b_syn"].mean()), "set_b_syn_std": float(sub["set_b_syn"].std(ddof=1)),
            "wins_mean": float(w["set_b_syn"].mean()), "loss_mean": float(l["set_b_syn"].mean()),
        }

    out = {
        "baseline_e6_0_test": base_metrics,
        "final_exp6_single_seed_test": single_metrics,
        "final_exp6_3seed_ensemble_test": ens_metrics,
        "player_group_generalization": subgroups,
        "uncertainty_diagnostics": uncertainty_diag,
        "stage2_selection_benchmark": sel_summary,
    }
    out_path = os.path.join(Config.RESULTS_DIR, "final_exp6_evaluation.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print("\n=== FINAL EXP 6 COMPREHENSIVE TEST & STAGE 2 RESULTS ===")
    print("Baseline E6_0 Test Overall:", {k: round(v, 3) for k, v in base_metrics["Overall"].items()})
    print("Final Exp 6 Ensemble Test Overall:", {k: round(v, 3) for k, v in ens_metrics["Overall"].items()})
    print("Stage 2 Overall:", json.dumps(sel_summary, indent=2))
    print(f"Saved to {out_path}")


if __name__ == "__main__":
    main()
