import os
import sys
import json
import torch
import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.dataset import load_v6_tables
from src.model import BipartiteV6_GRU_GATCN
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


def main():
    device = torch.device(Config.DEVICE)
    pm_df, h2h_map = load_v6_tables()
    seed_ckpts = [os.path.join(Config.CHECKPOINT_DIR, f"FINAL_EXP6_seed_{s}.pt") for s in [42, 101, 2026]]
    models_sc = [load_ckpt_model(p, device) for p in seed_ckpts]
    cfg0 = models_sc[0][1]["cfg"]
    sc0 = models_sc[0][1]["scaler_stats"]

    pool = IndiaPlayerPool()
    all_india = pool.get_all_india_eligible(min_career_matches=5)
    active_all = pool.get_active_india_pool(active_india_since="2021-01-01", min_india_matches=1)
    role_quotas = {"BATTER": 10, "WICKETKEEPER": 4, "ALLROUNDER": 7, "PACE_BOWLER": 9, "SPIN_BOWLER": 6}
    cand_active = pd.concat([active_all[active_all["tactical_role"] == r].head(q) for r, q in role_quotas.items()]).drop_duplicates("player_id").reset_index(drop=True)

    con = duckdb.connect(Config.CANONICAL_DB_PATH, read_only=True)
    name_map = dict(con.execute("SELECT player_id, canonical_name FROM dim_player_master").fetchall())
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

    def build_cand_graph(cand_df, opp_pids, fmt, mdate, mid):
        n_ind = len(cand_df)
        opp_list = list(opp_pids) if opp_pids is not None else []
        all_pids = list(cand_df["player_id"].values) + opp_list
        n_tot = len(all_pids)
        fmt_id = Config.FORMAT_MAP.get(fmt, 2)

        seqs = np.zeros((n_tot, seq_len, len(seq_cols)), dtype=np.float32)
        ctxs = np.zeros((n_tot, len(ctx_cols)), dtype=np.float32)
        r_idx = np.zeros(n_tot, dtype=np.int64)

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
                ctxs[k] = cx[idx - 1]
                r_idx[k] = rls[idx - 1]

        src_o = np.repeat(np.arange(n_ind), len(opp_list))
        dst_o = np.tile(np.arange(n_ind, n_tot), n_ind)
        src = np.concatenate([src_o, dst_o])
        dst = np.concatenate([dst_o, src_o])
        s_idx = np.arange(n_tot)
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
            torch.full((n_tot,), fmt_id, dtype=torch.long, device=device),
            torch.tensor(np.stack([all_s, all_d]), dtype=torch.long, device=device),
            torch.tensor(ctxs, device=device),
            torch.tensor(r_idx, dtype=torch.long, device=device),
            torch.tensor(e_attr, device=device),
        )

    def score_and_select(cand_df, opp_pids, fmt, mdate, mid, target_size):
        n_ind = len(cand_df)
        if n_ind < target_size:
            return {"top_k": [], "milp_nosyn": [], "milp_syn": []}
        x_s, f_t, e_i, x_c, r_t, e_a = build_cand_graph(cand_df, opp_pids, fmt, mdate, mid)

        vals_all, embs_all = [], []
        with torch.no_grad():
            for mdl, ck in models_sc:
                sci = ck["scaler_stats"]
                rat, pr_z, pw_z, emb = mdl(x_s, f_t, e_i, x_ctx=x_c, role_idx=r_t, edge_attr=e_a)
                pr_r = pr_z[:n_ind].cpu().numpy() * sci["y_runs_std"] + sci["y_runs_mean"]
                pw_r = pw_z[:n_ind].cpu().numpy() * sci["y_wkts_std"] + sci["y_wkts_mean"]
                vals_all.append(0.5 * (pr_r + 20.0 * pw_r) + 0.5 * (rat[:n_ind].cpu().numpy() * 20.0))
                embs_all.append(emb[:n_ind])

        raw_val = np.mean(vals_all, axis=0)
        ratings = 50.0 + (raw_val - raw_val.min()) / (raw_val.max() - raw_val.min() + 1e-6) * 45.0
        mean_emb = torch.mean(torch.stack(embs_all, dim=0), dim=0)
        lhb = torch.tensor(cand_df["is_lhb"].values, device=device)
        bc = [{"PACE": 1, "SPIN": 2, "NONE": 0}.get(c, 0) for c in cand_df["bowling_class"].values]
        S = models_sc[0][0].extract_synergy_matrix(mean_emb, lhb, bc).cpu().numpy()

        top_k = list(cand_df.iloc[np.argsort(-ratings)[:target_size]]["player_id"].values)
        r_nosyn = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=0.0).solve(format_name=fmt, target_size=target_size)
        r_syn = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=0.35).solve(format_name=fmt, target_size=target_size)
        return {
            "top_k": top_k,
            "milp_nosyn": list(r_nosyn["selected_xi"]["player_id"].values) if r_nosyn else [],
            "milp_syn": list(r_syn["selected_xi"]["player_id"].values) if r_syn else [],
        }

    fixtures = []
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

        fixtures.append({
            "match_id": mid,
            "start_date": s_date,
            "format": fmt,
            "opposition": row["opposition_team"],
            "outcome": row["outcome_cat"],
            "squad_size": int(len(sq_ids)),
            "set_a_overlap": int(len(set(resA["milp_syn"]) & sq_ids)),
            "set_a_pct": round(len(set(resA["milp_syn"]) & sq_ids) / denom_sq * 100.0, 2),
            "set_c_overlap": int(len(set(resC["milp_syn"]) & sq_ids)),
            "set_c_pct": round(len(set(resC["milp_syn"]) & sq_ids) / denom_sq * 100.0, 2),
            "set_b_topk_overlap": int(len(set(resB["top_k"]) & actual_xi)),
            "set_b_topk_pct": round(len(set(resB["top_k"]) & actual_xi) / 11.0 * 100.0, 2),
            "set_b_nosyn_overlap": int(len(set(resB["milp_nosyn"]) & actual_xi)),
            "set_b_nosyn_pct": round(len(set(resB["milp_nosyn"]) & actual_xi) / 11.0 * 100.0, 2),
            "set_b_syn_overlap": int(len(set(resB["milp_syn"]) & actual_xi)),
            "set_b_syn_pct": round(len(set(resB["milp_syn"]) & actual_xi) / 11.0 * 100.0, 2),
            "actual_xi_names": sorted([name_map.get(p, p) for p in actual_xi]),
            "role_milp_xi_names": [name_map.get(p, p) for p in resB["milp_nosyn"]],
            "syn_milp_xi_names": [name_map.get(p, p) for p in resB["milp_syn"]],
            "topk_xi_names": [name_map.get(p, p) for p in resB["top_k"]],
        })

    out_path = os.path.join(Config.RESULTS_DIR, "dashboard_india_130_exp6.json")
    with open(out_path, "w") as f:
        json.dump({"n_matches": len(fixtures), "fixtures": fixtures}, f, indent=2)
    print(f"Saved {len(fixtures)} Exp 6 India fixtures -> {out_path}")
    print(f"Check Role-MILP mean: {np.mean([x['set_b_nosyn_pct'] for x in fixtures]):.2f}% | Set C mean: {np.mean([x['set_c_pct'] for x in fixtures]):.2f}%")


if __name__ == "__main__":
    main()
