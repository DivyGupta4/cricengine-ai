import os
import sys
import json
import numpy as np
import pandas as pd
import torch

EXP6_DIR = os.path.abspath(os.path.dirname(__file__))
BASE_DIR = os.path.abspath(os.path.join(EXP6_DIR, "..", ".."))
DASH_DIR = os.path.join(BASE_DIR, "dashboard")
sys.path.insert(0, DASH_DIR)
sys.path.insert(0, EXP6_DIR)

import app as dash_app
from src.optimizer import PlayingXIOptimizer


def score_pool(cand_df, opp_pids, opp_names, opp_team, fmt, before_date, target_size,
               constraints, synergy_weight=0.0):
    n_ind = len(cand_df)
    cand_pids = cand_df["player_id"].tolist()
    cand_names = cand_df["canonical_name"].tolist()
    all_pids = cand_pids + opp_pids
    all_names = cand_names + opp_names
    all_teams = ["India"] * n_ind + [opp_team] * len(opp_pids)

    seqs_s, ctxs_s, roles, _ = dash_app._fetch_v6_inputs(all_pids, before_date, fmt, target_match_id=None)
    ei, ea, pair_meta, n_opp_edges = dash_app._fetch_bipartite_edges(all_pids, all_teams, before_date, match_id=None)
    ens_out = dash_app._score_bipartite_ensemble(seqs_s, ctxs_s, roles, fmt, ei, ea)

    raw_val = ens_out["raw_val"][:n_ind]
    ratings = 50.0 + (raw_val - raw_val.min()) / (raw_val.max() - raw_val.min() + 1e-6) * 45.0
    ind_emb = ens_out["mean_emb"][:n_ind]
    lhb = torch.tensor(cand_df["is_lhb"].values)
    bc = [{"PACE": 1, "SPIN": 2, "NONE": 0}.get(c, 0) for c in cand_df["bowling_class"].values]
    S = dash_app.EXP6_MODELS[0][1].extract_synergy_matrix(ind_emb, lhb, bc).numpy()

    pr_ind = ens_out["pred_runs"][:n_ind]
    pr_std = ens_out["runs_std"][:n_ind]
    pw_ind = ens_out["pred_wkts"][:n_ind]
    pw_std = ens_out["wkts_std"][:n_ind]

    cand_df = cand_df.copy().reset_index(drop=True)
    cand_df["pred_runs"] = np.round(pr_ind, 1)
    cand_df["runs_std"] = np.round(pr_std, 2)
    cand_df["pi90_low"] = np.round(np.maximum(0.0, pr_ind - dash_app.PI90_HALFWIDTH), 1)
    cand_df["pi90_high"] = np.round(pr_ind + dash_app.PI90_HALFWIDTH, 1)
    cand_df["pred_wkts"] = np.round(pw_ind, 2)
    cand_df["wkts_std"] = np.round(pw_std, 3)
    cand_df["model_rating"] = np.round(ratings, 1)
    cand_df["in_official_squad"] = cand_df["player_id"].isin(dash_app.SL_2026_OFFICIAL_SET)
    cand_df["top_h2h_attn"] = [
        dash_app._top_incoming_attention(i, all_pids, all_names, all_teams, ens_out, pair_meta, top_k=2)
        for i in range(n_ind)
    ]

    opt = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=synergy_weight)
    res = opt.solve(format_name=fmt, target_size=target_size, adaptive_clamp=False, **constraints)
    return res, cand_df, n_opp_edges


def main():
    fmt = "ODI"
    before_date = "2026-12-05"
    opp_team = "Sri Lanka"

    opp_df = dash_app.con.execute(f"""
        SELECT f.match_id, f.match_format, CAST(f.start_date AS VARCHAR) AS start_date,
               f.player_id, pm.canonical_name
        FROM read_parquet('{dash_app.V6_PM_PARQUET}') f
        JOIN dim_player_master pm ON f.player_id = pm.player_id
        WHERE f.match_id = (
            SELECT match_id FROM read_parquet('{dash_app.V6_PM_PARQUET}')
            WHERE team_name = 'Sri Lanka' AND CAST(start_date AS VARCHAR) < '{before_date}'
            ORDER BY CASE WHEN match_format = 'ODI' THEN 0 ELSE 1 END ASC, start_date DESC
            LIMIT 1
        ) AND f.team_name = 'Sri Lanka'
        ORDER BY COALESCE(f.batting_position_clean, 99)
        LIMIT 11
    """).df()
    opp_pids = opp_df["player_id"].tolist()
    opp_names = opp_df["canonical_name"].tolist()
    opp_ref = f"Sri Lanka XI from {str(opp_df.iloc[0]['start_date'])[:10]} (ODI match {opp_df.iloc[0]['match_id']})"

    # Step 1: Select our OWN 15-player India ODI Squad (5 Batters, 2 Keepers, 3 All-Rounders, 5 Bowlers)
    # Restrict active pool to players who played India ODI before 2026-12-05 (active since 2023-01-01)
    odi_pids = set(
        r[0] for r in dash_app.con.execute(
            f"SELECT DISTINCT player_id FROM read_parquet('{dash_app.V6_PM_PARQUET}') WHERE team_name='India' AND match_format='ODI' AND CAST(start_date AS VARCHAR) >= '2023-01-01' AND CAST(start_date AS VARCHAR) < '{before_date}'"
        ).fetchall()
    )
    active_df = dash_app.INDIA_POOL.get_active_india_pool(active_india_since="2023-01-01", min_india_matches=1)
    active_df = active_df[active_df["player_id"].isin(odi_pids)].copy()
    active_df = active_df[
        active_df.apply(lambda r: dash_app.INDIA_POOL.is_player_available(r["canonical_name"], before_date, fmt), axis=1)
    ].sort_values(["india_matches", "last_india_date"], ascending=[False, False]).reset_index(drop=True)
    role_quotas = {"BATTER": 14, "WICKETKEEPER": 6, "ALLROUNDER": 10, "PACE_BOWLER": 14, "SPIN_BOWLER": 8}
    cand_own = pd.concat(
        [active_df[active_df["tactical_role"] == r].head(q) for r, q in role_quotas.items()]
    ).drop_duplicates("player_id").reset_index(drop=True)

    own_15_constraints = dict(
        min_spec_batters=5, max_spec_batters=5,
        min_keepers=2, max_keepers=2,
        min_allrounders=3, max_allrounders=3,
        min_spec_bowlers=5, max_spec_bowlers=5,
        k_pace=3, k_spin=1, min_bowlers=7, min_batters=10,
    )
    res_own15, scored_own, edges_own = score_pool(
        cand_own, opp_pids, opp_names, opp_team, fmt, before_date, 15, own_15_constraints, synergy_weight=0.0
    )

    # Step 2: Select Optimal 11-Player Playing XI strictly from Official BCCI 15-Man Tour Squad
    official_df = dash_app.INDIA_POOL.pool_df[
        dash_app.INDIA_POOL.pool_df["player_id"].isin(dash_app.SL_2026_OFFICIAL_SET)
    ].copy().reset_index(drop=True)

    xi_constraints = dict(
        min_spec_batters=4, max_spec_batters=5,
        min_keepers=1, max_keepers=2,
        min_allrounders=1, max_allrounders=3,
        min_spec_bowlers=3, max_spec_bowlers=4,
        k_pace=2, k_spin=1, min_bowlers=5, min_batters=6,
    )
    res_off_xi, scored_off15, edges_off = score_pool(
        official_df, opp_pids, opp_names, opp_team, fmt, before_date, 11, xi_constraints, synergy_weight=0.0
    )

    cols = [
        "player_id", "canonical_name", "tactical_role", "bowling_class",
        "pred_runs", "runs_std", "pi90_low", "pi90_high",
        "pred_wkts", "wkts_std", "model_rating", "in_official_squad", "top_h2h_attn",
    ]
    own_sel = res_own15["selected_xi"][cols]
    off_sel = res_off_xi["selected_xi"][cols]
    bench = scored_off15[~scored_off15["player_id"].isin(set(off_sel["player_id"]))][cols].sort_values("model_rating", ascending=False)

    out = {
        "as_of_date": before_date,
        "format": fmt,
        "opponent_reference": opp_ref,
        "opponent_xi": opp_names,
        "own_15_squad": {
            "success": res_own15["success"],
            "role_tally": res_own15["role_tally"],
            "official_overlap": int(own_sel["in_official_squad"].sum()),
            "graph_edges": int(edges_own),
            "selected": dash_app.df_to_records(own_sel),
            "top_ranked_pool": dash_app.df_to_records(scored_own[cols].sort_values("model_rating", ascending=False).head(30)),
        },
        "official_15_scored": dash_app.df_to_records(scored_off15[cols].sort_values("model_rating", ascending=False)),
        "official_playing_xi": {
            "success": res_off_xi["success"],
            "role_tally": res_off_xi["role_tally"],
            "graph_edges": int(edges_off),
            "selected": dash_app.df_to_records(off_sel),
            "reserves_bench": dash_app.df_to_records(bench),
        },
    }
    out_path = os.path.join(EXP6_DIR, "results", "ind_vs_sl_2026_odi_prediction.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    dash_app.con.close()

    print(f"Opponent: {opp_ref} -> {opp_names}")
    print(f"\n=== 1. MODEL'S OWN 15-PLAYER ODI SQUAD (5 BAT / 2 WK / 3 AR / 5 BOWL) ===")
    print("Tally:", out["own_15_squad"]["role_tally"], "| Overlap with Official BCCI 15:", out["own_15_squad"]["official_overlap"], "/ 15")
    for i, r in enumerate(out["own_15_squad"]["selected"], 1):
        tag = "[BCCI 15]" if r["in_official_squad"] else "[MODEL PICK]"
        print(f"  {i:2d}. {r['canonical_name']:20s} | {r['tactical_role']:12s} ({r['bowling_class']:4s}) | Runs={r['pred_runs']:5.1f} | Wkts={r['pred_wkts']:4.2f} | Score={r['model_rating']:4.1f} {tag}")

    print(f"\n=== 2. MODEL'S PLAYING XI FROM OFFICIAL BCCI 15-MAN SQUAD ===")
    print("Tally:", out["official_playing_xi"]["role_tally"])
    for i, r in enumerate(out["official_playing_xi"]["selected"], 1):
        print(f"  {i:2d}. {r['canonical_name']:20s} | {r['tactical_role']:12s} ({r['bowling_class']:4s}) | Runs={r['pred_runs']:5.1f} [{r['pi90_low']:.1f}-{r['pi90_high']:.1f}] | Wkts={r['pred_wkts']:4.2f} | Score={r['model_rating']:4.1f}")
    print("Bench (4):", [(r["canonical_name"], r["tactical_role"], r["pred_runs"], r["pred_wkts"], r["model_rating"]) for r in out["official_playing_xi"]["reserves_bench"]])


if __name__ == "__main__":
    main()
