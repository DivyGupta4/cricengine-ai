import numpy as np
import pandas as pd
import duckdb
import torch
from torch_geometric.data import Data
from src.config import Config


def load_v6_tables():
    """Loads pre-validated v6 Parquet tables once into RAM."""
    con = duckdb.connect()
    pm_df = con.execute(f"SELECT * FROM read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}') ORDER BY start_date ASC, match_id ASC, player_id ASC").df()
    h2h_df = con.execute(f"SELECT * FROM read_parquet('{Config.V6_H2H_PARQUET}')").df()
    con.close()

    pm_df["role_idx"] = pm_df["enriched_role"].map(Config.ROLE_MAP).fillna(0).astype(np.int64)
    pm_df["format_idx"] = pm_df["match_format"].map(Config.FORMAT_MAP).fillna(2).astype(np.int64)
    pm_df["start_date_str"] = pm_df["start_date"].astype(str).str[:10]

    # Build fast O(1) dictionary: (match_id, batter_id, bowler_id) -> (h2h_log_balls, h2h_shrunk_sr, h2h_shrunk_dismissal_rate, h2h_prior_reliability)
    h2h_map = {}
    mids = h2h_df["match_id"].values
    bats = h2h_df["batter_id"].values
    bwls = h2h_df["bowler_id"].values
    feats = h2h_df[["h2h_log_balls", "h2h_shrunk_sr", "h2h_shrunk_dismissal_rate", "h2h_prior_reliability"]].values.astype(np.float32)
    for m, bt, bw, ft in zip(mids, bats, bwls, feats):
        h2h_map[(m, bt, bw)] = ft

    return pm_df, h2h_map


def fit_train_scalers(pm_df, seq_cols, ctx_cols, scaler_type="standard", train_end_year=2022):
    """
    Fits preprocessing STRICTLY on training rows (year <= train_end_year).
    Never uses validation or test rows!
    """
    train_mask = (pm_df["year"] <= train_end_year).values
    train_df = pm_df[train_mask]

    def fit_matrix(vals):
        if scaler_type == "robust":
            med = np.median(vals, axis=0).astype(np.float32)
            q75 = np.percentile(vals, 75, axis=0)
            q25 = np.percentile(vals, 25, axis=0)
            iqr = np.where((q75 - q25) > 1e-4, q75 - q25, np.std(vals, axis=0)).astype(np.float32)
            scale = np.where(iqr > 1e-4, iqr, 1.0).astype(np.float32)
            return med, scale
        mu = np.mean(vals, axis=0).astype(np.float32)
        sd = np.std(vals, axis=0).astype(np.float32)
        sd = np.where(sd > 1e-4, sd, 1.0).astype(np.float32)
        return mu, sd

    seq_vals = train_df[seq_cols].values.astype(np.float32)
    seq_center, seq_scale = fit_matrix(seq_vals)

    ctx_center, ctx_scale = None, None
    if len(ctx_cols) > 0:
        ctx_vals = train_df[ctx_cols].values.astype(np.float32)
        ctx_center, ctx_scale = fit_matrix(ctx_vals)

    # Target runs (col 0 of BASE/SEQ) and wickets ALWAYS normalized with Standard mean/std from TRAIN <2023 for exact run/wicket MAE comparison
    y_runs_mean = float(np.mean(train_df["runs_scored"].values))
    y_runs_std = float(max(1e-4, np.std(train_df["runs_scored"].values)))
    y_wkts_mean = float(np.mean(train_df["wickets_credited"].values))
    y_wkts_std = float(max(1e-4, np.std(train_df["wickets_credited"].values)))

    # Field involvements mean/std for supervised rating target (batting + bowling + fielding impact)
    y_fld_mean = float(np.mean(train_df["total_fielding_involvements"].values))
    y_fld_std = float(max(1e-4, np.std(train_df["total_fielding_involvements"].values)))

    return {
        "scaler_type": scaler_type,
        "seq_cols": list(seq_cols),
        "ctx_cols": list(ctx_cols),
        "seq_center": seq_center,
        "seq_scale": seq_scale,
        "ctx_center": ctx_center,
        "ctx_scale": ctx_scale,
        "y_runs_mean": y_runs_mean,
        "y_runs_std": y_runs_std,
        "y_wkts_mean": y_wkts_mean,
        "y_wkts_std": y_wkts_std,
        "y_fld_mean": y_fld_mean,
        "y_fld_std": y_fld_std,
    }


def build_split_graphs(
    pm_df,
    h2h_map,
    scaler_stats,
    seq_len=5,
    use_h2h_edges=False,
    history_mode="all_formats",  # 'all_formats' | 'same_format' | 'hybrid'
    train_end_year=2022,
    val_year=2023,
):
    """
    Constructs Train / Val / Test graph lists chronologically with zero same-day or future leakage:
    Player histories for all matches on day D only contain matches strictly < D!
    """
    seq_cols = scaler_stats["seq_cols"]
    ctx_cols = scaler_stats["ctx_cols"]
    D_seq = len(seq_cols)
    D_ctx = len(ctx_cols)

    x_seq_all = ((pm_df[seq_cols].values.astype(np.float32) - scaler_stats["seq_center"]) / scaler_stats["seq_scale"]).astype(np.float32)
    if scaler_stats["scaler_type"] == "robust":
        x_seq_all = np.clip(x_seq_all, -10.0, 10.0)

    if D_ctx > 0:
        x_ctx_all = ((pm_df[ctx_cols].values.astype(np.float32) - scaler_stats["ctx_center"]) / scaler_stats["ctx_scale"]).astype(np.float32)
        if scaler_stats["scaler_type"] == "robust":
            x_ctx_all = np.clip(x_ctx_all, -10.0, 10.0)
    else:
        x_ctx_all = None

    y_runs_z = ((pm_df["runs_scored"].values.astype(np.float32) - scaler_stats["y_runs_mean"]) / scaler_stats["y_runs_std"]).astype(np.float32)
    y_wkts_z = ((pm_df["wickets_credited"].values.astype(np.float32) - scaler_stats["y_wkts_mean"]) / scaler_stats["y_wkts_std"]).astype(np.float32)
    y_fld_z = ((pm_df["total_fielding_involvements"].values.astype(np.float32) - scaler_stats["y_fld_mean"]) / scaler_stats["y_fld_std"]).astype(np.float32)
    y_all = np.stack([y_runs_z, y_wkts_z, y_fld_z], axis=1)

    years = pm_df["year"].to_numpy(dtype=np.int64)
    mids = pm_df["match_id"].to_numpy(dtype=str)
    pids = pm_df["player_id"].to_numpy(dtype=str)
    teams = pm_df["team_name"].to_numpy(dtype=str)
    fmts = pm_df["format_idx"].to_numpy(dtype=np.int64)
    roles = pm_df["role_idx"].to_numpy(dtype=np.int64)
    dates = pm_df["start_date_str"].to_numpy(dtype=str)

    # Group contiguous match blocks in sorted order
    train_graphs, val_graphs, test_graphs = [], [], []

    player_hist_all = {}
    player_hist_fmt = {}

    # Track same-day match groups so no match on day D enters another match's history on day D!
    n_rows = len(pm_df)
    i = 0
    while i < n_rows:
        cur_date = dates[i]
        day_end = i
        while day_end < n_rows and dates[day_end] == cur_date:
            day_end += 1

        # Process every match inside day [i, day_end) WITHOUT mutating histories yet
        m_start = i
        while m_start < day_end:
            cur_mid = mids[m_start]
            m_end = m_start
            while m_end < day_end and mids[m_end] == cur_mid:
                m_end += 1

            num_players = m_end - m_start
            if num_players >= 14:
                yr = int(years[m_start])
                fmt_id = int(fmts[m_start])
                m_pids = pids[m_start:m_end]
                m_teams = teams[m_start:m_end]

                seqs = np.zeros((num_players, seq_len, D_seq), dtype=np.float32)
                for p_idx, pid in enumerate(m_pids):
                    if history_mode == "same_format":
                        h = player_hist_fmt.get((pid, fmt_id), [])
                    elif history_mode == "hybrid":
                        # First half same format (if available), rest recent overall
                        hf = player_hist_fmt.get((pid, fmt_id), [])
                        ha = player_hist_all.get(pid, [])
                        h_f = hf[-(seq_len // 2):] if len(hf) > 0 else []
                        h_a = ha[-(seq_len - len(h_f)):] if len(ha) > 0 else []
                        h = h_a + h_f
                    else:
                        h = player_hist_all.get(pid, [])

                    if len(h) > 0:
                        sl = h[-seq_len:]
                        seqs[p_idx, seq_len - len(sl):] = np.asarray(sl, dtype=np.float32)

                # Opponent-only bipartite edges (u -> v where team_u != team_v)
                diff_mask = (m_teams[:, None] != m_teams[None, :])
                src, dst = np.where(diff_mask)

                if use_h2h_edges:
                    # Include explicit self-loops (u -> u) so edge_attr captures is_self_loop=1
                    self_idx = np.arange(num_players)
                    all_src = np.concatenate([src, self_idx])
                    all_dst = np.concatenate([dst, self_idx])
                    E = len(all_src)
                    e_attr = np.zeros((E, 7), dtype=np.float32)
                    # Opposing edges: [0, has_h2h, dir_is_batter_to_bowler, log_balls, shrunk_sr, shrunk_wkt_rate, reliability]
                    for e_k in range(len(src)):
                        u_pid = m_pids[src[e_k]]
                        v_pid = m_pids[dst[e_k]]
                        # Check u batting vs v bowling, and u bowling vs v batting
                        h_bat = h2h_map.get((cur_mid, u_pid, v_pid))
                        h_bwl = h2h_map.get((cur_mid, v_pid, u_pid))
                        if h_bat is not None:
                            e_attr[e_k, 1] = 1.0
                            e_attr[e_k, 2] = 1.0  # batter u -> bowler v
                            e_attr[e_k, 3:7] = h_bat
                        elif h_bwl is not None:
                            e_attr[e_k, 1] = 1.0
                            e_attr[e_k, 2] = 0.0  # bowler u -> batter v
                            e_attr[e_k, 3:7] = h_bwl
                        else:
                            e_attr[e_k, 4] = 100.0  # Prior baseline SR
                    # Normalize H2H SR roughly to 0-mean scale like shrunk_sr/100
                    e_attr[:, 4] = (e_attr[:, 4] - 100.0) / 50.0
                    # Self-loops
                    e_attr[len(src):, 0] = 1.0
                    edge_index = torch.tensor(np.stack([all_src, all_dst]), dtype=torch.long)
                    edge_attr_t = torch.tensor(e_attr, dtype=torch.float32)
                else:
                    edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long)
                    edge_attr_t = None

                gd = Data(
                    x_seq=torch.from_numpy(seqs),
                    format_idx=torch.full((num_players,), fmt_id, dtype=torch.long),
                    role_idx=torch.tensor(roles[m_start:m_end], dtype=torch.long),
                    edge_index=edge_index,
                    y=torch.from_numpy(y_all[m_start:m_end].copy()),
                    num_nodes=num_players,
                    match_id=cur_mid,
                )
                if x_ctx_all is not None:
                    gd.x_ctx = torch.from_numpy(x_ctx_all[m_start:m_end].copy())
                if edge_attr_t is not None:
                    gd.edge_attr = edge_attr_t

                if yr <= train_end_year:
                    train_graphs.append(gd)
                elif yr == val_year:
                    val_graphs.append(gd)
                elif yr > val_year:
                    test_graphs.append(gd)

            m_start = m_end

        # After ALL matches on cur_date finish, append their rows to player histories
        for r_idx in range(i, day_end):
            pid = pids[r_idx]
            fmt_id = int(fmts[r_idx])
            vec = x_seq_all[r_idx]
            player_hist_all.setdefault(pid, []).append(vec)
            player_hist_fmt.setdefault((pid, fmt_id), []).append(vec)

        i = day_end

    return train_graphs, val_graphs, test_graphs
