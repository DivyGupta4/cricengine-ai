import os
import sys
import json
import torch
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, ttest_ind, mannwhitneyu
from torch_geometric.loader import DataLoader
import duckdb
import matplotlib.pyplot as plt
from tqdm import tqdm

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.model import BipartiteScaled_GRU_GATCN
from src.india_pool import IndiaPlayerPool
from src.optimizer import PlayingXIOptimizer
from train_bipartite import BipartiteCricketDataset


def evaluate_regression_by_format(model, test_loader, scaler_mean, scaler_std, device):
    model.eval()
    fmt_map = {0: "Test", 1: "ODI", 2: "T20"}
    buckets = {k: {"pr": [], "tr": [], "pw": [], "tw": [], "prat": [], "trat": []} for k in ["Test", "ODI", "T20", "Overall"]}

    with torch.no_grad():
        for b in tqdm(test_loader, desc="Evaluating 50,647 Test Rows"):
            b = b.to(device)
            rat, pr, pw, _ = model(b.x_seq, b.format_idx, b.edge_index)
            pr_r = pr.cpu().numpy() * scaler_std[0] + scaler_mean[0]
            tr_r = b.y[:, 0].cpu().numpy() * scaler_std[0] + scaler_mean[0]
            pw_r = pw.cpu().numpy() * scaler_std[7] + scaler_mean[7]
            tw_r = b.y[:, 1].cpu().numpy() * scaler_std[7] + scaler_mean[7]
            prat = rat.cpu().numpy()
            trat = (b.y[:, 0] + b.y[:, 1]).cpu().numpy()
            fids = b.format_idx.cpu().numpy()

            for arr, key in [(pr_r, "pr"), (tr_r, "tr"), (pw_r, "pw"), (tw_r, "tw"), (prat, "prat"), (trat, "trat")]:
                buckets["Overall"][key].append(arr)
            for fid, fn in fmt_map.items():
                m = (fids == fid)
                if m.any():
                    for arr, key in [(pr_r, "pr"), (tr_r, "tr"), (pw_r, "pw"), (tw_r, "tw"), (prat, "prat"), (trat, "trat")]:
                        buckets[fn][key].append(arr[m])

    report = {}
    print("\n=== FORMAT-WISE REGRESSION & TOLERANCE ACCURACY (UNSTANDARDIZED) ===")
    for scope in ["Test", "ODI", "T20", "Overall"]:
        pr_r = np.concatenate(buckets[scope]["pr"])
        tr_r = np.concatenate(buckets[scope]["tr"])
        pw_r = np.concatenate(buckets[scope]["pw"])
        tw_r = np.concatenate(buckets[scope]["tw"])
        prat = np.concatenate(buckets[scope]["prat"])
        trat = np.concatenate(buckets[scope]["trat"])

        runs_mae = float(np.mean(np.abs(pr_r - tr_r)))
        wkts_mae = float(np.mean(np.abs(pw_r - tw_r)))
        r_corr = float(pearsonr(pr_r, tr_r)[0])
        w_corr = float(pearsonr(pw_r, tw_r)[0])
        rat_corr = float(pearsonr(prat, trat)[0])

        tol_10r = float((np.abs(pr_r - tr_r) <= 10.0).mean() * 100.0)
        tol_15r = float((np.abs(pr_r - tr_r) <= 15.0).mean() * 100.0)
        tol_20r = float((np.abs(pr_r - tr_r) <= 20.0).mean() * 100.0)
        tol_05w = float((np.abs(pw_r - tw_r) <= 0.5).mean() * 100.0)
        tol_10w = float((np.abs(pw_r - tw_r) <= 1.0).mean() * 100.0)

        report[scope] = {
            "sample_size": int(len(pr_r)),
            "runs_mae": runs_mae,
            "runs_pearson_r": r_corr,
            "runs_acc_pm10": tol_10r,
            "runs_acc_pm15": tol_15r,
            "runs_acc_pm20": tol_20r,
            "wkts_mae": wkts_mae,
            "wkts_pearson_r": w_corr,
            "wkts_acc_pm05": tol_05w,
            "wkts_acc_pm10": tol_10w,
            "rating_pearson_r": rat_corr,
        }
        print(f"  {scope:7s} (N={len(pr_r):5d}) | Runs MAE={runs_mae:5.2f} (r={r_corr:.3f}, +/-10r:{tol_10r:5.1f}%, +/-15r:{tol_15r:5.1f}%, +/-20r:{tol_20r:5.1f}%) | Wkts MAE={wkts_mae:.3f} (r={w_corr:.3f}, +/-0.5w:{tol_05w:5.1f}%, +/-1.0w:{tol_10w:5.1f}%)")
    return report


def main():
    device = torch.device(Config.DEVICE)
    ckpt_path = os.path.join(Config.CHECKPOINT_DIR, "best_bipartite_scaled.pt")
    if not os.path.exists(ckpt_path):
        print(f"Checkpoint not found at {ckpt_path}")
        return

    ckpt = torch.load(ckpt_path, map_location=device, weights_only=False)
    sm, ss = ckpt["scaler_stats"]["mean"], ckpt["scaler_stats"]["std"]
    print(f"Loaded Exp 5 checkpoint: Epoch {ckpt['epoch']} | Params: {ckpt['total_params']:,d} | Best Val Loss: {ckpt['best_val_loss']:.4f}")

    model = BipartiteScaled_GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        format_emb_dim=Config.FORMAT_EMB_DIM,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gru_dropout=Config.GRU_DROPOUT,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS,
        gat_dropout=Config.GAT_DROPOUT
    ).to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    # 1. Regression & Tolerance Accuracy on full 2,309 test matches (50,647 rows)
    test_ds = BipartiteCricketDataset(split="test", scaler_stats=ckpt["scaler_stats"])
    test_loader = DataLoader(test_ds, batch_size=64, shuffle=False)
    reg_report = evaluate_regression_by_format(model, test_loader, sm, ss, device)

    # 2. Final Human-Constrained MILP Selection Benchmark across 130 India Matches (2024-2026)
    pool = IndiaPlayerPool()
    all_india_eligible = pool.get_all_india_eligible(min_career_matches=5)
    active_india_all = pool.get_active_india_pool(active_india_since="2021-01-01", min_india_matches=1)
    role_quotas = {"BATTER": 10, "WICKETKEEPER": 4, "ALLROUNDER": 7, "PACE_BOWLER": 9, "SPIN_BOWLER": 6}
    cand_active_pool = pd.concat([active_india_all[active_india_all['tactical_role'] == r].head(q) for r, q in role_quotas.items()]).drop_duplicates("player_id").reset_index(drop=True)

    con = duckdb.connect()
    con.execute(f"ATTACH '{Config.CANONICAL_DB_PATH}' AS cric (READ_ONLY);")
    relevant_pids = set(cand_active_pool['player_id']).union(set(all_india_eligible[all_india_eligible['india_matches'] >= 1]['player_id']))
    pid_list_str = ", ".join([f"'{pid}'" for pid in relevant_pids])
    hist_df = con.execute(f"""
        SELECT player_id, match_id, start_date, {", ".join(Config.FEATURE_COLS)}
        FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
        WHERE in_starting_xi = TRUE AND player_id IN ({pid_list_str})
        ORDER BY start_date ASC, match_id ASC
    """).df()
    for col in Config.FEATURE_COLS:
        hist_df[col] = pd.to_numeric(hist_df[col], errors='coerce').fillna(0.0).astype(np.float32)
    hist_df[Config.FEATURE_COLS] = ((hist_df[Config.FEATURE_COLS].values - sm) / ss).astype(np.float32)
    hist_df['start_date_str'] = hist_df['start_date'].astype(str).str[:10]
    player_hist_lookup = {pid: (grp['start_date_str'].values, grp[Config.FEATURE_COLS].values) for pid, grp in hist_df.groupby('player_id', sort=False)}

    matches_df = con.execute(f"""
        WITH match_starting_xi AS (
            SELECT match_id, match_format, start_date, opposition_team, venue_name, list(player_id) as actual_xi_ids
            FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
            WHERE team_name = 'India' AND strftime(try_cast(start_date as date), '%Y') >= '2024' AND in_starting_xi = TRUE
            GROUP BY match_id, match_format, start_date, opposition_team, venue_name
            HAVING COUNT(DISTINCT player_id) = 11
        ),
        series_squads AS (
            SELECT m1.match_id, list(DISTINCT p2.player_id) as series_squad_ids
            FROM match_starting_xi m1
            JOIN cric.dim_match m2 ON m1.match_format = m2.match_format AND abs(date_diff('day', try_cast(m1.start_date as date), try_cast(m2.start_date as date))) <= 35
            JOIN cric.fact_match_participation p2 ON m2.match_id = p2.match_id AND p2.team_name = 'India'
            GROUP BY m1.match_id
        ),
        opp_starting_xi AS (
            SELECT match_id, list(player_id) as opp_xi_ids
            FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
            WHERE team_name != 'India' AND strftime(try_cast(start_date as date), '%Y') >= '2024' AND in_starting_xi = TRUE
            GROUP BY match_id
        )
        SELECT m.match_id, m.match_format, m.start_date, m.opposition_team, m.venue_name,
               CASE WHEN c.outcome_winner = 'India' THEN 'WIN'
                    WHEN c.outcome_winner IS NOT NULL AND c.outcome_winner != 'India' AND c.outcome_result IS NULL THEN 'LOSS'
                    ELSE 'OTHER' END as outcome_cat,
               m.actual_xi_ids, s.series_squad_ids, o.opp_xi_ids
        FROM match_starting_xi m
        LEFT JOIN cric.dim_match_context c ON m.match_id = c.match_id
        LEFT JOIN series_squads s ON m.match_id = s.match_id
        LEFT JOIN opp_starting_xi o ON m.match_id = o.match_id
        ORDER BY m.start_date ASC
    """).df()

    # Load opposition histories too so bipartite graph has real opponents!
    opp_pids = set(pid for lst in matches_df['opp_xi_ids'].dropna() for pid in lst)
    opp_pid_str = ", ".join([f"'{pid}'" for pid in opp_pids])
    opp_hist_df = con.execute(f"""
        SELECT player_id, match_id, start_date, {", ".join(Config.FEATURE_COLS)}
        FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
        WHERE in_starting_xi = TRUE AND player_id IN ({opp_pid_str})
        ORDER BY start_date ASC, match_id ASC
    """).df()
    con.close()
    for col in Config.FEATURE_COLS:
        opp_hist_df[col] = pd.to_numeric(opp_hist_df[col], errors='coerce').fillna(0.0).astype(np.float32)
    opp_hist_df[Config.FEATURE_COLS] = ((opp_hist_df[Config.FEATURE_COLS].values - sm) / ss).astype(np.float32)
    opp_hist_df['start_date_str'] = opp_hist_df['start_date'].astype(str).str[:10]
    for pid, grp in opp_hist_df.groupby('player_id', sort=False):
        player_hist_lookup[pid] = (grp['start_date_str'].values, grp[Config.FEATURE_COLS].values)

    def get_seq(pids, match_date_str):
        seqs = np.zeros((len(pids), Config.SEQUENCE_LENGTH, Config.INPUT_DIM), dtype=np.float32)
        for i, pid in enumerate(pids):
            if pid in player_hist_lookup:
                dates, feats = player_hist_lookup[pid]
                idx = np.searchsorted(dates, match_date_str, side='left')
                if idx > 0:
                    sl = feats[max(0, idx - Config.SEQUENCE_LENGTH):idx]
                    seqs[i, Config.SEQUENCE_LENGTH - len(sl):] = sl
        return seqs

    def solve_bipartite_pool(cand_df, opp_pids_list, fmt, match_date_str, target_size):
        if len(cand_df) < target_size:
            return set(), []
        N_ind = len(cand_df)
        opp_list = list(opp_pids_list) if opp_pids_list is not None else []
        N_opp = len(opp_list)
        all_pids = list(cand_df['player_id'].values) + opp_list
        N_tot = N_ind + N_opp

        x_seq = torch.tensor(get_seq(all_pids, match_date_str), device=device)
        # Bipartite edges: India candidates <-> Opposition XI ONLY!
        if N_opp > 0:
            src1 = np.repeat(np.arange(N_ind), N_opp)
            dst1 = np.tile(np.arange(N_ind, N_tot), N_ind)
            src = np.concatenate([src1, dst1])
            dst = np.concatenate([dst1, src1])
            edge_idx = torch.tensor(np.stack([src, dst]), dtype=torch.long, device=device)
        else:
            edge_idx = torch.empty((2, 0), dtype=torch.long, device=device)

        f_idx = Config.FORMAT_MAP.get(fmt, 2)
        with torch.no_grad():
            rat, pr_z, pw_z, emb_all = model(x_seq, torch.tensor(f_idx, device=device), edge_idx)
            emb_ind = emb_all[:N_ind]
            lhb_mask = torch.tensor(cand_df['is_lhb'].values, device=device)
            b_classes = [{"PACE": 1, "SPIN": 2, "NONE": 0}.get(c, 0) for c in cand_df['bowling_class'].values]
            S = model.extract_synergy_matrix(emb_ind, lhb_mask, b_classes).detach().cpu().numpy()

            # Combine trained rating_head + cricket match-equity score
            pr_raw = pr_z[:N_ind].detach().cpu().numpy() * ss[0] + sm[0]
            pw_raw = pw_z[:N_ind].detach().cpu().numpy() * ss[7] + sm[7]
            raw_val = 0.5 * (pr_raw + 20.0 * pw_raw) + 0.5 * (rat[:N_ind].detach().cpu().numpy() * 20.0)
            ratings = 50.0 + (raw_val - raw_val.min()) / (raw_val.max() - raw_val.min() + 1e-6) * 45.0

        opt = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=Config.SYNERGY_WEIGHT)
        res = opt.solve(format_name=fmt, target_size=target_size)
        if not res:
            return set(), []
        return set(res["selected_xi"]["player_id"].values), list(res["selected_xi"]["canonical_name"].values)

    records = []
    for _, row in tqdm(matches_df.iterrows(), total=len(matches_df), desc="Exp 5 Bipartite MILP (130 Matches)"):
        fmt = row['match_format']
        s_date = str(row['start_date'])[:10]
        actual_xi = set(row['actual_xi_ids'])
        squad_ids = (set(row['series_squad_ids']) if row['series_squad_ids'] is not None else set()).union(actual_xi)
        denom_sq = float(min(15, max(len(squad_ids), 11)))
        opp_xi = row['opp_xi_ids']

        # Setting A: 15-player Squad from Active Pool
        pA, _ = solve_bipartite_pool(cand_active_pool, opp_xi, fmt, s_date, 15)
        # Setting C: 15-player Squad, Injury-Filtered
        cand_inj = cand_active_pool[cand_active_pool.apply(lambda r: pool.is_player_available(r['canonical_name'], s_date, fmt), axis=1)].copy().reset_index(drop=True)
        pC, _ = solve_bipartite_pool(cand_inj, opp_xi, fmt, s_date, 15)
        # Setting B: 11-player XI from Touring Squad
        cand_sq = all_india_eligible[all_india_eligible['player_id'].isin(squad_ids)].copy().reset_index(drop=True)
        pB, _ = solve_bipartite_pool(cand_sq, opp_xi, fmt, s_date, 11)

        records.append({
            "match_id": row['match_id'], "format": fmt, "start_date": s_date, "outcome": row['outcome_cat'],
            "set_a_sq_pct": len(pA.intersection(squad_ids)) / denom_sq * 100.0,
            "set_a_xi_cov": len(pA.intersection(actual_xi)) / 11.0 * 100.0,
            "set_c_sq_pct": len(pC.intersection(squad_ids)) / denom_sq * 100.0,
            "set_c_xi_cov": len(pC.intersection(actual_xi)) / 11.0 * 100.0,
            "set_b_xi_pct": len(pB.intersection(actual_xi)) / 11.0 * 100.0,
        })

    df_res = pd.DataFrame(records)
    print("\n=== EXP 5 (SCALED BIPARTITE) 130 INDIA MATCHES SUMMARY (MEAN +/- STD) ===")
    print(f"  Setting A (15-Man Squad):  {df_res['set_a_sq_pct'].mean():.2f}% +/- {df_res['set_a_sq_pct'].std(ddof=1):.2f}% | XI Cov: {df_res['set_a_xi_cov'].mean():.2f}%")
    print(f"  Setting C (15-Man InjFilt):{df_res['set_c_sq_pct'].mean():.2f}% +/- {df_res['set_c_sq_pct'].std(ddof=1):.2f}% | XI Cov: {df_res['set_c_xi_cov'].mean():.2f}%")
    print(f"  Setting B (11-Man XI):     {df_res['set_b_xi_pct'].mean():.2f}% +/- {df_res['set_b_xi_pct'].std(ddof=1):.2f}%")

    fmt_summary = {}
    for fmt in ["Test", "ODI", "T20"]:
        sub = df_res[df_res['format'] == fmt]
        w = sub[sub['outcome'] == 'WIN']
        l = sub[sub['outcome'] == 'LOSS']
        fmt_summary[fmt] = {
            "set_a_mean": float(sub['set_a_sq_pct'].mean()), "set_a_std": float(sub['set_a_sq_pct'].std(ddof=1)),
            "set_c_mean": float(sub['set_c_sq_pct'].mean()), "set_c_std": float(sub['set_c_sq_pct'].std(ddof=1)),
            "set_b_mean": float(sub['set_b_xi_pct'].mean()), "set_b_std": float(sub['set_b_xi_pct'].std(ddof=1)),
            "wins_mean": float(w['set_b_xi_pct'].mean()), "wins_std": float(w['set_b_xi_pct'].std(ddof=1)),
            "loss_mean": float(l['set_b_xi_pct'].mean()), "loss_std": float(l['set_b_xi_pct'].std(ddof=1)),
        }
        print(f"  {fmt:4s} | Set A: {fmt_summary[fmt]['set_a_mean']:.1f}+/-{fmt_summary[fmt]['set_a_std']:.1f}% | Set C: {fmt_summary[fmt]['set_c_mean']:.1f}+/-{fmt_summary[fmt]['set_c_std']:.1f}% | Set B: {fmt_summary[fmt]['set_b_mean']:.1f}+/-{fmt_summary[fmt]['set_b_std']:.1f}% (Wins {len(w)}: {fmt_summary[fmt]['wins_mean']:.1f}%, Losses {len(l)}: {fmt_summary[fmt]['loss_mean']:.1f}%)")

    out = {
        "total_params": int(ckpt["total_params"]),
        "best_epoch": int(ckpt["epoch"]),
        "best_val_loss": float(ckpt["best_val_loss"]),
        "regression_by_format": reg_report,
        "selection_overall": {
            "set_a_mean": float(df_res['set_a_sq_pct'].mean()), "set_a_std": float(df_res['set_a_sq_pct'].std(ddof=1)), "set_a_xi_cov": float(df_res['set_a_xi_cov'].mean()),
            "set_c_mean": float(df_res['set_c_sq_pct'].mean()), "set_c_std": float(df_res['set_c_sq_pct'].std(ddof=1)), "set_c_xi_cov": float(df_res['set_c_xi_cov'].mean()),
            "set_b_mean": float(df_res['set_b_xi_pct'].mean()), "set_b_std": float(df_res['set_b_xi_pct'].std(ddof=1)),
        },
        "selection_by_format": fmt_summary
    }
    with open(os.path.join(Config.RESULTS_DIR, "exp5_evaluation_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("Saved Exp 5 evaluation results.")


if __name__ == "__main__":
    main()
