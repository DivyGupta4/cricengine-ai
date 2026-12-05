import os
import sys
import json
import io
import threading
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import duckdb
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "curated", "cricengine.duckdb")
ENRICHED_PLAYER_PARQUET = os.path.join(DATA_DIR, "enrichment_v3b", "dim_player_master_enriched.parquet")
FEATURE_PARQUET_V3B = os.path.join(DATA_DIR, "feature_store_v3b", "player_match", "**", "*.parquet")
RATING_CURR_PARQUET = os.path.join(DATA_DIR, "rating_store_v4", "player_rating_current", "**", "*.parquet")
RATING_HIST_PARQUET = os.path.join(DATA_DIR, "rating_store_v4", "player_rating_history", "**", "*.parquet")
VORP_PARQUET = os.path.join(DATA_DIR, "predictive_store_v4c", "player_match_vorp", "**", "*.parquet")

EXP6_DIR = os.path.join(BASE_DIR, "experiments", "06_cricengine_v6")
EXP6_RESULTS_DIR = os.path.join(EXP6_DIR, "results")
EXP6_CKPT_DIR = os.path.join(EXP6_DIR, "checkpoints")
EXP6_EVAL_JSON = os.path.join(EXP6_RESULTS_DIR, "final_exp6_evaluation.json")
EXP6_ABL_FEAT_JSON = os.path.join(EXP6_RESULTS_DIR, "ablation_features_summary.json")
EXP6_ABL_H2H_JSON = os.path.join(EXP6_RESULTS_DIR, "ablation_h2h_losses_summary.json")
EXP6_TUNING_JSON = os.path.join(EXP6_RESULTS_DIR, "tuning_summary.json")
EXP6_ROLLING_JSON = os.path.join(EXP6_RESULTS_DIR, "rolling_validation_summary.json")
EXP6_INDIA_130_JSON = os.path.join(EXP6_RESULTS_DIR, "dashboard_india_130_exp6.json")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

sys.path.insert(0, EXP6_DIR)
from src.config import Config
from src.model import BipartiteV6_GRU_GATCN
from src.india_pool import IndiaPlayerPool
from src.optimizer import PlayingXIOptimizer

V6_PM_PARQUET = Config.V6_PLAYER_MATCH_PARQUET
V6_H2H_PARQUET = Config.V6_H2H_PARQUET

DUCKDB_TABLES = [
    "dim_match", "dim_match_context", "dim_player_master",
    "fact_ball_by_ball", "fact_delivery_dismissal", "fact_dismissal_fielder",
    "fact_innings", "fact_match_official", "fact_match_participation",
    "fact_match_replacement", "fact_pairwise_synergy_matrix",
    "player_source_identity", "data_quality_results", "data_source_manifest",
]

PARQUET_VIEWS = {
    "v6.player_match_v6": V6_PM_PARQUET,
    "v6.matchup_h2h_v6": V6_H2H_PARQUET,
    "enrichment_v3b.dim_player_master_enriched": ENRICHED_PLAYER_PARQUET,
    "feature_store_v3b.player_match": FEATURE_PARQUET_V3B,
    "rating_store_v4.player_rating_current": RATING_CURR_PARQUET,
    "rating_store_v4.player_rating_history": RATING_HIST_PARQUET,
    "predictive_store_v4c.player_match_vorp": VORP_PARQUET,
}


def _read_json_safe(path, default=None):
    if not os.path.exists(path):
        return {} if default is None else default
    with open(path, "r") as f:
        return json.load(f)


def _load_exp6_ensemble():
    models = []
    for seed in (42, 101, 2026):
        ckpt_path = os.path.join(EXP6_CKPT_DIR, f"FINAL_EXP6_seed_{seed}.pt")
        if not os.path.exists(ckpt_path):
            continue
        ck = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        cfg = ck["cfg"]
        mdl = BipartiteV6_GRU_GATCN(
            seq_input_dim=len(cfg["seq_cols"]),
            context_dim=len(cfg["ctx_cols"]),
            format_emb_dim=cfg.get("format_emb_dim", 32),
            role_emb_dim=cfg.get("role_emb_dim", 16),
            gru_hidden_dim=cfg.get("gru_hidden_dim", 160),
            gru_num_layers=cfg.get("gru_num_layers", 2),
            gru_dropout=cfg.get("dropout", 0.15),
            gat_hidden_dim=cfg.get("gat_hidden_dim", 128),
            gat_heads=cfg.get("gat_heads", 8),
            gat_dropout=cfg.get("dropout", 0.15),
            edge_dim=7 if cfg.get("use_h2h_edges", True) else 0,
        )
        mdl.load_state_dict(ck["model_state_dict"])
        mdl.eval()
        models.append((seed, mdl, ck))
    if not models:
        raise RuntimeError(f"No Exp 6 checkpoints found in {EXP6_CKPT_DIR}")
    return models


db_lock = threading.Lock()
infer_lock = threading.Lock()
con = duckdb.connect(DB_PATH, read_only=True)
EXP6_MODELS = _load_exp6_ensemble()
CFG0 = EXP6_MODELS[0][2]["cfg"]
SC0 = EXP6_MODELS[0][2]["scaler_stats"]
SEQ_COLS = CFG0["seq_cols"]
CTX_COLS = CFG0["ctx_cols"]
EDGE_COLS = Config.EDGE_FEATURE_COLS
SEQ_LEN = CFG0.get("seq_len", 15)
EXP6_EVAL = _read_json_safe(EXP6_EVAL_JSON, {})
PI90_HALFWIDTH = float(
    EXP6_EVAL.get("uncertainty_diagnostics", {}).get("conformal_90pct_halfwidth_runs", 29.75714)
)
INDIA_POOL = IndiaPlayerPool()

# Official 15-player India ODI Squad for Sri Lanka Tour of India 2026
SL_2026_OFFICIAL_SQUAD_IDS = [
    "b4b99816",  # Shubman Gill (C)
    "740742ef",  # RG Sharma (Rohit Sharma)
    "ba607b88",  # V Kohli (Virat Kohli)
    "85ec8e33",  # SS Iyer (Shreyas Iyer)
    "b17e2f24",  # KL Rahul (WK)
    "752f7486",  # Ishan Kishan (WK)
    "45a43fe2",  # RD Gaikwad (Ruturaj Gaikwad)
    "f19ccfad",  # Washington Sundar
    "fe93fd9d",  # RA Jadeja (Ravindra Jadeja)
    "aad0c365",  # Nithish Kumar Reddy
    "8d2c70ad",  # Kuldeep Yadav
    "462411b3",  # JJ Bumrah
    "244048f6",  # Arshdeep Singh
    "99258814",  # Gurnoor Brar
    "2f49c897",  # Mohammed Siraj
]
SL_2026_OFFICIAL_SET = set(SL_2026_OFFICIAL_SQUAD_IDS)


def df_to_records(df):
    records = []
    for row in df.to_dict(orient="records"):
        clean = {}
        for k, v in row.items():
            if v is None:
                clean[k] = None
            elif isinstance(v, (bool, np.bool_)):
                clean[k] = bool(v)
            elif isinstance(v, (float, np.floating)):
                fv = float(v)
                clean[k] = None if (np.isnan(fv) or np.isinf(fv)) else round(fv, 4)
            elif hasattr(v, "isoformat"):
                clean[k] = str(v)[:10] if "00:00:00" in str(v) else str(v)
            elif isinstance(v, (int, np.integer)):
                clean[k] = int(v)
            else:
                clean[k] = v
        records.append(clean)
    return records


def sql_escape(val):
    return str(val).replace("'", "''")


def _scale_matrix(arr, center, scale, scaler_type):
    z = ((arr.astype(np.float32) - center) / scale).astype(np.float32)
    if scaler_type == "robust":
        z = np.clip(z, -10.0, 10.0)
    return z


def _build_hybrid_slice(hist_df, fmt_id, seq_len):
    if len(hist_df) == 0:
        return hist_df
    hf = hist_df[hist_df["format_idx"] == fmt_id].tail(seq_len // 2)
    need_all = seq_len - len(hf)
    ha = hist_df.tail(need_all) if need_all > 0 else hist_df.iloc[0:0]
    comb = pd.concat([ha, hf], axis=0) if len(hf) > 0 else ha
    return comb.reset_index(drop=True)


def _fetch_v6_inputs(pids, before_date, fmt, target_match_id=None):
    """
    Constructs Exp 6 inputs for `pids` strictly < `before_date` (using target match's
    exact pre-match context row when `target_match_id` is supplied and present in v6).
    """
    n_tot = len(pids)
    fmt_id = Config.FORMAT_MAP.get(fmt, 2)
    pids_sql = ", ".join([f"'{sql_escape(p)}'" for p in pids]) if pids else "''"
    bdate_esc = sql_escape(before_date)

    seq_sql_cols = ", ".join(SEQ_COLS)
    ctx_sql_cols = ", ".join(CTX_COLS)

    with db_lock:
        hist_df = con.execute(f"""
            SELECT player_id, match_id, match_format, CAST(start_date AS VARCHAR) AS start_date,
                   enriched_role, {seq_sql_cols}, {ctx_sql_cols}
            FROM read_parquet('{V6_PM_PARQUET}')
            WHERE player_id IN ({pids_sql}) AND CAST(start_date AS VARCHAR) < '{bdate_esc}'
            ORDER BY start_date ASC, match_id ASC
        """).df()

        target_ctx_df = None
        if target_match_id:
            target_ctx_df = con.execute(f"""
                SELECT player_id, enriched_role, runs_scored, wickets_credited,
                       total_fielding_involvements, team_name, {ctx_sql_cols}
                FROM read_parquet('{V6_PM_PARQUET}')
                WHERE match_id = '{sql_escape(target_match_id)}' AND player_id IN ({pids_sql})
            """).df()

    if len(hist_df) > 0:
        hist_df["format_idx"] = hist_df["match_format"].map(Config.FORMAT_MAP).fillna(2).astype(np.int64)
        for col in SEQ_COLS + CTX_COLS:
            hist_df[col] = pd.to_numeric(hist_df[col], errors="coerce").fillna(0.0).astype(np.float32)

    target_ctx_map = {}
    if target_ctx_df is not None and len(target_ctx_df) > 0:
        for col in CTX_COLS:
            target_ctx_df[col] = pd.to_numeric(target_ctx_df[col], errors="coerce").fillna(0.0).astype(np.float32)
        for _, r in target_ctx_df.iterrows():
            target_ctx_map[r["player_id"]] = r

    seqs_scaled = np.zeros((n_tot, SEQ_LEN, len(SEQ_COLS)), dtype=np.float32)
    ctxs_scaled = np.zeros((n_tot, len(CTX_COLS)), dtype=np.float32)
    roles = np.zeros(n_tot, dtype=np.int64)

    hist_by_pid = {pid: grp for pid, grp in hist_df.groupby("player_id", sort=False)} if len(hist_df) > 0 else {}
    for idx, pid in enumerate(pids):
        grp = hist_by_pid.get(pid)
        if grp is not None and len(grp) > 0:
            comb = _build_hybrid_slice(grp, fmt_id, SEQ_LEN)
            raw_seq = comb[SEQ_COLS].values.astype(np.float32)
            scaled_seq = _scale_matrix(raw_seq, SC0["seq_center"], SC0["seq_scale"], SC0["scaler_type"])
            seqs_scaled[idx, SEQ_LEN - len(comb):] = scaled_seq

        trow = target_ctx_map.get(pid)
        if trow is not None:
            raw_ctx = trow[CTX_COLS].values.astype(np.float32)
            ctxs_scaled[idx] = _scale_matrix(raw_ctx, SC0["ctx_center"], SC0["ctx_scale"], SC0["scaler_type"])
            roles[idx] = Config.ROLE_MAP.get(str(trow["enriched_role"]), 0)
        elif grp is not None and len(grp) > 0:
            same_fmt = grp[grp["format_idx"] == fmt_id]
            last_row = same_fmt.iloc[-1] if len(same_fmt) > 0 else grp.iloc[-1]
            raw_ctx = last_row[CTX_COLS].values.astype(np.float32)
            ctxs_scaled[idx] = _scale_matrix(raw_ctx, SC0["ctx_center"], SC0["ctx_scale"], SC0["scaler_type"])
            roles[idx] = Config.ROLE_MAP.get(str(last_row["enriched_role"]), 0)

    return seqs_scaled, ctxs_scaled, roles, target_ctx_map


def _fetch_bipartite_edges(pids, teams, before_date, match_id=None):
    """
    Constructs opponent-only bipartite graph edges (u -> v with team_u != team_v)
    plus explicit self-loops and 7D Bayesian-smoothed H2H edge attributes.
    """
    n_tot = len(pids)
    teams_arr = np.asarray(teams, dtype=str)
    diff_mask = teams_arr[:, None] != teams_arr[None, :]
    src, dst = np.where(diff_mask)

    pids_sql = ", ".join([f"'{sql_escape(p)}'" for p in pids]) if pids else "''"
    h2h_map = {}

    if match_id:
        with db_lock:
            h2h_df = con.execute(f"""
                SELECT batter_id, bowler_id, h2h_balls, h2h_runs, h2h_wkts,
                       h2h_log_balls, h2h_shrunk_sr, h2h_shrunk_dismissal_rate, h2h_prior_reliability
                FROM read_parquet('{V6_H2H_PARQUET}')
                WHERE match_id = '{sql_escape(match_id)}'
            """).df()
        for _, r in h2h_df.iterrows():
            h2h_map[(r["batter_id"], r["bowler_id"])] = (
                np.array([r["h2h_log_balls"], r["h2h_shrunk_sr"], r["h2h_shrunk_dismissal_rate"], r["h2h_prior_reliability"]], dtype=np.float32),
                int(r["h2h_balls"]), int(r["h2h_runs"]), int(r["h2h_wkts"]),
            )
    else:
        bdate_esc = sql_escape(before_date)
        with db_lock:
            h2h_df = con.execute(f"""
                SELECT
                    b.batter_id, b.bowler_id,
                    COUNT(CASE WHEN COALESCE(b.wides, 0) = 0 THEN 1 END)::FLOAT AS h2h_balls,
                    SUM(b.runs_batter)::FLOAT AS h2h_runs,
                    SUM(CASE WHEN COALESCE(d.bowler_credited, FALSE) THEN 1 ELSE 0 END)::FLOAT AS h2h_wkts
                FROM fact_ball_by_ball b
                JOIN dim_match dm ON b.match_id = dm.match_id
                JOIN fact_innings i ON b.match_id = i.match_id AND b.innings_num = i.innings_num
                LEFT JOIN fact_delivery_dismissal d ON b.ball_id = d.ball_id
                WHERE i.is_super_over = FALSE AND b.match_phase != 'SUPER_OVER'
                  AND CAST(dm.start_date AS VARCHAR) < '{bdate_esc}'
                  AND b.batter_id IN ({pids_sql}) AND b.bowler_id IN ({pids_sql})
                GROUP BY b.batter_id, b.bowler_id
            """).df()
        for _, r in h2h_df.iterrows():
            balls = float(r["h2h_balls"])
            runs = float(r["h2h_runs"])
            wkts = float(r["h2h_wkts"])
            vec = np.array([
                np.log1p(balls),
                (runs + 30.0) * 100.0 / (balls + 30.0),
                (wkts + 1.0) * 30.0 / (balls + 30.0),
                balls / (balls + 30.0),
            ], dtype=np.float32)
            h2h_map[(r["batter_id"], r["bowler_id"])] = (vec, int(balls), int(runs), int(wkts))

    self_idx = np.arange(n_tot)
    all_src = np.concatenate([src, self_idx])
    all_dst = np.concatenate([dst, self_idx])
    e_attr = np.zeros((len(all_src), 7), dtype=np.float32)
    pair_meta = {}

    for ek in range(len(src)):
        u_pid, v_pid = pids[src[ek]], pids[dst[ek]]
        hb = h2h_map.get((u_pid, v_pid))
        hw = h2h_map.get((v_pid, u_pid))
        if hb is not None:
            e_attr[ek, 1], e_attr[ek, 2], e_attr[ek, 3:7] = 1.0, 1.0, hb[0]
            pair_meta[(int(src[ek]), int(dst[ek]))] = ("bat->bowl", hb[1], hb[2], hb[3], float(hb[0][1]), float(hb[0][2]))
        elif hw is not None:
            e_attr[ek, 1], e_attr[ek, 2], e_attr[ek, 3:7] = 1.0, 0.0, hw[0]
            pair_meta[(int(src[ek]), int(dst[ek]))] = ("bowl->bat", hw[1], hw[2], hw[3], float(hw[0][1]), float(hw[0][2]))
        else:
            e_attr[ek, 4] = 100.0

    e_attr[:, 4] = (e_attr[:, 4] - 100.0) / 50.0
    e_attr[len(src):, 0] = 1.0

    edge_index = torch.tensor(np.stack([all_src, all_dst]), dtype=torch.long)
    edge_attr = torch.tensor(e_attr, dtype=torch.float32)
    return edge_index, edge_attr, pair_meta, len(src)


def _score_bipartite_ensemble(seqs_s, ctxs_s, roles, fmt, edge_index, edge_attr):
    """
    Runs 3-seed Exp 6 ensemble + GAT1 opponent attention weight extraction on CPU.
    """
    n_tot = seqs_s.shape[0]
    fmt_id = Config.FORMAT_MAP.get(fmt, 2)
    x_seq = torch.tensor(seqs_s, dtype=torch.float32)
    x_ctx = torch.tensor(ctxs_s, dtype=torch.float32)
    r_t = torch.tensor(roles, dtype=torch.long)
    f_t = torch.full((n_tot,), fmt_id, dtype=torch.long)

    pr_seeds, pw_seeds, rat_seeds, emb_seeds = [], [], [], []
    with infer_lock, torch.no_grad():
        for _, mdl, ck in EXP6_MODELS:
            sci = ck["scaler_stats"]
            rat, pr_z, pw_z, emb = mdl(x_seq, f_t, edge_index, x_ctx=x_ctx, role_idx=r_t, edge_attr=edge_attr)
            pr_r = pr_z.numpy() * sci["y_runs_std"] + sci["y_runs_mean"]
            pw_r = pw_z.numpy() * sci["y_wkts_std"] + sci["y_wkts_mean"]
            pr_seeds.append(pr_r)
            pw_seeds.append(pw_r)
            rat_seeds.append(0.5 * (pr_r + 20.0 * pw_r) + 0.5 * (rat.numpy() * 20.0))
            emb_seeds.append(emb)

        # Extract head-averaged GAT1 attention weights from Seed 42 for explainability
        _, mdl0, _ = EXP6_MODELS[0]
        f_emb = mdl0.format_emb(f_t).unsqueeze(1).expand(-1, seqs_s.shape[1], -1)
        _, h_n = mdl0.gru(torch.cat([x_seq, f_emb], dim=-1))
        h_temp = mdl0.gru_norm(h_n[-1])
        h_node = torch.cat([h_temp, mdl0.ctx_proj(mdl0.ctx_norm(x_ctx)), mdl0.role_emb(r_t)], dim=-1)
        x_in_gat = mdl0.node_proj(h_node)
        _, (att_ei, att_alpha) = mdl0.gat1(x_in_gat, edge_index, edge_attr=edge_attr, return_attention_weights=True)
        att_src = att_ei[0].numpy()
        att_dst = att_ei[1].numpy()
        att_mean = att_alpha.mean(dim=-1).numpy()

    pr_mean = np.mean(pr_seeds, axis=0)
    pr_std = np.std(pr_seeds, axis=0)
    pw_mean = np.mean(pw_seeds, axis=0)
    pw_std = np.std(pw_seeds, axis=0)
    raw_val = np.mean(rat_seeds, axis=0)
    mean_emb = torch.mean(torch.stack(emb_seeds, dim=0), dim=0)

    return {
        "pred_runs": pr_mean,
        "runs_std": pr_std,
        "pred_wkts": pw_mean,
        "wkts_std": pw_std,
        "raw_val": raw_val,
        "mean_emb": mean_emb,
        "att_src": att_src,
        "att_dst": att_dst,
        "att_mean": att_mean,
    }


def _top_incoming_attention(node_idx, pids, names, teams, ens_out, pair_meta, top_k=3):
    att_src, att_dst, att_mean = ens_out["att_src"], ens_out["att_dst"], ens_out["att_mean"]
    mask = (att_dst == node_idx) & (att_src != node_idx)
    idxs = np.where(mask)[0]
    if len(idxs) == 0:
        return []
    order = idxs[np.argsort(-att_mean[idxs])[:top_k]]
    out = []
    for k in order:
        s = int(att_src[k])
        pm = pair_meta.get((s, node_idx))
        out.append({
            "source_name": names[s],
            "source_team": teams[s],
            "attention": round(float(att_mean[k]), 4),
            "h2h_balls": pm[1] if pm else 0,
            "h2h_runs": pm[2] if pm else 0,
            "h2h_wkts": pm[3] if pm else 0,
        })
    return out


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, content_type):
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        qget = lambda k, d="": qs.get(k, [d])[0]

        try:
            if path == "/" or path == "/index.html":
                return self._send_file(os.path.join(STATIC_DIR, "index.html"), "text/html; charset=utf-8")

            if path == "/api/meta":
                with db_lock:
                    table_counts = []
                    for t in DUCKDB_TABLES:
                        cnt = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                        table_counts.append({"name": t, "kind": "DuckDB 3NF", "rows": int(cnt)})
                    for vname, vpath in PARQUET_VIEWS.items():
                        cnt = con.execute(f"SELECT COUNT(*) FROM read_parquet('{vpath}', hive_partitioning=true)").fetchone()[0]
                        kind = "Exp 6 Store" if vname.startswith("v6.") else "Parquet Store"
                        table_counts.append({"name": vname, "kind": kind, "rows": int(cnt)})
                    formats = [r[0] for r in con.execute("SELECT DISTINCT match_format FROM dim_match ORDER BY 1").fetchall()]
                    teams = [r[0] for r in con.execute("SELECT DISTINCT team_1 FROM dim_match UNION SELECT DISTINCT team_2 FROM dim_match ORDER BY 1").fetchall()]
                    years = [str(r[0]) for r in con.execute("SELECT DISTINCT strftime(start_date, '%Y') AS y FROM dim_match WHERE start_date IS NOT NULL ORDER BY y DESC").fetchall()]
                return self._send_json({
                    "tables": table_counts,
                    "formats": formats,
                    "teams": teams,
                    "years": years,
                    "seq_cols": SEQ_COLS,
                    "ctx_cols": CTX_COLS,
                    "edge_cols": EDGE_COLS,
                    "pi90_halfwidth": round(PI90_HALFWIDTH, 2),
                    "model_info": {
                        "name": "BipartiteV6_GRU_GATCN (3-Seed Ensemble: 42, 101, 2026)",
                        "params_per_seed": int(sum(p.numel() for p in EXP6_MODELS[0][1].parameters())),
                        "seq_shape": [SEQ_LEN, len(SEQ_COLS)],
                        "context_dim": len(CTX_COLS),
                        "scaler": "RobustScaler (Med/IQR, clipped [-10, +10])",
                        "loss": "Huber (delta=0.75, weights 1.0 : 8.0 : 0.5)",
                    },
                })

            if path == "/api/matches":
                fmt = qget("format")
                team = qget("team")
                year = qget("year")
                q = qget("q")
                page = max(1, int(qget("page", "1")))
                limit = min(100, max(1, int(qget("limit", "24"))))
                offset = (page - 1) * limit

                where = ["1=1"]
                if fmt:
                    where.append(f"m.match_format = '{sql_escape(fmt)}'")
                if team:
                    t_esc = sql_escape(team)
                    where.append(f"(m.team_1 = '{t_esc}' OR m.team_2 = '{t_esc}')")
                if year:
                    where.append(f"strftime(m.start_date, '%Y') = '{sql_escape(year)}'")
                if q:
                    qe = sql_escape(q)
                    where.append(f"(m.match_id ILIKE '%{qe}%' OR m.team_1 ILIKE '%{qe}%' OR m.team_2 ILIKE '%{qe}%' OR COALESCE(c.venue_name,'') ILIKE '%{qe}%' OR COALESCE(m.competition_name,'') ILIKE '%{qe}%')")
                where_sql = " AND ".join(where)

                with db_lock:
                    total = con.execute(f"SELECT COUNT(*) FROM dim_match m LEFT JOIN dim_match_context c ON m.match_id = c.match_id WHERE {where_sql}").fetchone()[0]
                    df = con.execute(f"""
                        SELECT
                            m.match_id, m.match_format, m.competition_name, CAST(m.start_date AS VARCHAR) AS start_date,
                            m.team_1, m.team_2, c.venue_name, c.city, c.outcome_winner, c.outcome_result,
                            c.win_by_type, c.win_by_margin, c.toss_winner, c.toss_decision,
                            (SELECT string_agg(batting_team || ' ' || total_runs_scored || '/' || total_wickets_lost, '  •  ' ORDER BY innings_num)
                             FROM fact_innings fi WHERE fi.match_id = m.match_id AND COALESCE(fi.is_super_over, FALSE) = FALSE) AS scores_summary
                        FROM dim_match m
                        LEFT JOIN dim_match_context c ON m.match_id = c.match_id
                        WHERE {where_sql}
                        ORDER BY m.start_date DESC, m.match_id DESC
                        LIMIT {limit} OFFSET {offset}
                    """).df()
                return self._send_json({"total": int(total), "page": page, "limit": limit, "matches": df_to_records(df)})

            if path.startswith("/api/match/"):
                match_id = urllib.parse.unquote(path.split("/api/match/", 1)[1])
                mid_esc = sql_escape(match_id)
                with db_lock:
                    info_df = con.execute(f"""
                        SELECT m.*, c.venue_name, c.city, c.toss_winner, c.toss_decision,
                               c.outcome_winner, c.outcome_result, c.win_by_type, c.win_by_margin, c.event_name, c.match_number
                        FROM dim_match m LEFT JOIN dim_match_context c ON m.match_id = c.match_id
                        WHERE m.match_id = '{mid_esc}'
                    """).df()
                    if len(info_df) == 0:
                        return self._send_json({"error": "Match not found"}, 404)

                    innings_df = con.execute(f"SELECT * FROM fact_innings WHERE match_id = '{mid_esc}' ORDER BY innings_num").df()

                    batting_df = con.execute(f"""
                        WITH bat_stats AS (
                            SELECT
                                b.innings_num, b.batter_id AS player_id,
                                MIN(b.over_num * 100 + b.delivery_num) AS first_ball_ord,
                                SUM(b.runs_batter) AS runs,
                                COUNT(CASE WHEN COALESCE(b.wides, 0) = 0 THEN 1 END) AS balls,
                                SUM(CASE WHEN b.runs_batter = 4 THEN 1 ELSE 0 END) AS fours,
                                SUM(CASE WHEN b.runs_batter = 6 THEN 1 ELSE 0 END) AS sixes
                            FROM fact_ball_by_ball b
                            WHERE b.match_id = '{mid_esc}'
                            GROUP BY b.innings_num, b.batter_id
                        ),
                        dismissals AS (
                            SELECT
                                d.innings_num, d.player_out_id, d.dismissal_kind,
                                MAX(b.bowler_id) AS bowler_id,
                                string_agg(COALESCE(f.fielder_name_raw, ''), ', ') AS fielders
                            FROM fact_delivery_dismissal d
                            JOIN fact_ball_by_ball b ON d.ball_id = b.ball_id
                            LEFT JOIN fact_dismissal_fielder f ON d.dismissal_id = f.dismissal_id
                            WHERE d.match_id = '{mid_esc}'
                            GROUP BY d.innings_num, d.player_out_id, d.dismissal_kind
                        )
                        SELECT
                            bs.innings_num, pm.canonical_name AS player_name, bs.player_id,
                            bs.runs, bs.balls, bs.fours, bs.sixes,
                            ROUND(CASE WHEN bs.balls > 0 THEN bs.runs * 100.0 / bs.balls ELSE 0 END, 2) AS sr,
                            COALESCE(d.dismissal_kind, 'not out') AS dismissal_kind,
                            bow_pm.canonical_name AS dismissal_bowler,
                            d.fielders AS dismissal_fielders
                        FROM bat_stats bs
                        JOIN dim_player_master pm ON bs.player_id = pm.player_id
                        LEFT JOIN dismissals d ON bs.innings_num = d.innings_num AND bs.player_id = d.player_out_id
                        LEFT JOIN dim_player_master bow_pm ON d.bowler_id = bow_pm.player_id
                        ORDER BY bs.innings_num, bs.first_ball_ord
                    """).df()

                    bowling_df = con.execute(f"""
                        WITH bowl_stats AS (
                            SELECT
                                b.innings_num, b.bowler_id AS player_id,
                                MIN(b.over_num * 100 + b.delivery_num) AS first_ball_ord,
                                COUNT(CASE WHEN b.is_legal_delivery THEN 1 END) AS legal_balls,
                                SUM(b.runs_batter + COALESCE(b.wides,0) + COALESCE(b.noballs,0)) AS runs_conceded,
                                SUM(CASE WHEN COALESCE(d.bowler_credited, FALSE) THEN 1 ELSE 0 END) AS wickets,
                                SUM(CASE WHEN (b.runs_batter + COALESCE(b.wides,0) + COALESCE(b.noballs,0)) = 0 THEN 1 ELSE 0 END) AS dots
                            FROM fact_ball_by_ball b
                            LEFT JOIN fact_delivery_dismissal d ON b.ball_id = d.ball_id
                            WHERE b.match_id = '{mid_esc}'
                            GROUP BY b.innings_num, b.bowler_id
                        )
                        SELECT
                            bw.innings_num, pm.canonical_name AS player_name, bw.player_id,
                            CAST(bw.legal_balls / 6 AS VARCHAR) || CASE WHEN bw.legal_balls % 6 > 0 THEN '.' || CAST(bw.legal_balls % 6 AS VARCHAR) ELSE '' END AS overs,
                            bw.runs_conceded, bw.wickets, bw.dots,
                            ROUND(CASE WHEN bw.legal_balls > 0 THEN bw.runs_conceded * 6.0 / bw.legal_balls ELSE 0 END, 2) AS econ
                        FROM bowl_stats bw
                        JOIN dim_player_master pm ON bw.player_id = pm.player_id
                        ORDER BY bw.innings_num, bw.first_ball_ord
                    """).df()

                    balls_df = con.execute(f"""
                        SELECT
                            b.innings_num, b.over_num, b.delivery_num, b.match_phase,
                            bat.canonical_name AS batter, bow.canonical_name AS bowler,
                            b.runs_batter, b.runs_extras, b.runs_total, b.is_wicket,
                            d.dismissal_kind
                        FROM fact_ball_by_ball b
                        JOIN dim_player_master bat ON b.batter_id = bat.player_id
                        JOIN dim_player_master bow ON b.bowler_id = bow.player_id
                        LEFT JOIN fact_delivery_dismissal d ON b.ball_id = d.ball_id
                        WHERE b.match_id = '{mid_esc}'
                        ORDER BY b.innings_num, b.over_num, b.delivery_num
                        LIMIT 1500
                    """).df()

                    v6_df = con.execute(f"""
                        SELECT pm.canonical_name, f.player_id, f.team_name, f.enriched_role, f.batting_position_clean,
                               f.pre_r_bat, f.pre_r_bowl, f.pre_vorp_rating,
                               {", ".join([f"f.{c}" for c in SEQ_COLS])},
                               f.venue_historical_park_factor, f.opposition_bowling_quality_index, f.pre_obs_count
                        FROM read_parquet('{V6_PM_PARQUET}') f
                        JOIN dim_player_master pm ON f.player_id = pm.player_id
                        WHERE f.match_id = '{mid_esc}'
                        ORDER BY f.team_name, COALESCE(f.batting_position_clean, 99), f.player_id
                    """).df()

                    h2h_df = con.execute(f"""
                        SELECT bat.canonical_name AS batter, bow.canonical_name AS bowler,
                               h.h2h_balls, h.h2h_runs, h.h2h_wkts,
                               ROUND(h.h2h_shrunk_sr, 2) AS shrunk_sr,
                               ROUND(h.h2h_shrunk_dismissal_rate, 3) AS shrunk_wkt_rate,
                               ROUND(h.h2h_prior_reliability, 3) AS reliability
                        FROM read_parquet('{V6_H2H_PARQUET}') h
                        JOIN dim_player_master bat ON h.batter_id = bat.player_id
                        JOIN dim_player_master bow ON h.bowler_id = bow.player_id
                        WHERE h.match_id = '{mid_esc}'
                        ORDER BY h.h2h_balls DESC
                        LIMIT 120
                    """).df()

                # Live Exp 6 3-seed prediction + GAT1 opponent attention for this match
                exp6_preds = []
                n_opp_edges = 0
                if len(v6_df) >= 2:
                    minfo = info_df.iloc[0]
                    mdate = str(minfo["start_date"])[:10]
                    mfmt = str(minfo["match_format"])
                    m_pids = v6_df["player_id"].tolist()
                    m_names = v6_df["canonical_name"].tolist()
                    m_teams = v6_df["team_name"].tolist()
                    seqs_s, ctxs_s, roles, t_ctx = _fetch_v6_inputs(m_pids, mdate, mfmt, target_match_id=match_id)
                    ei, ea, pair_meta, n_opp_edges = _fetch_bipartite_edges(m_pids, m_teams, mdate, match_id=match_id)
                    ens_out = _score_bipartite_ensemble(seqs_s, ctxs_s, roles, mfmt, ei, ea)

                    raw_val = ens_out["raw_val"]
                    norm_scores = 50.0 + (raw_val - raw_val.min()) / (raw_val.max() - raw_val.min() + 1e-6) * 45.0
                    for idx_p, pid in enumerate(m_pids):
                        tr = t_ctx.get(pid)
                        pr = float(ens_out["pred_runs"][idx_p])
                        pw = float(ens_out["pred_wkts"][idx_p])
                        tops = _top_incoming_attention(idx_p, m_pids, m_names, m_teams, ens_out, pair_meta, top_k=3)
                        exp6_preds.append({
                            "player_id": pid,
                            "canonical_name": m_names[idx_p],
                            "team_name": m_teams[idx_p],
                            "enriched_role": str(v6_df.iloc[idx_p]["enriched_role"]),
                            "pre_r_bat": round(float(v6_df.iloc[idx_p]["pre_r_bat"]), 1),
                            "pre_r_bowl": round(float(v6_df.iloc[idx_p]["pre_r_bowl"]), 1),
                            "pred_runs": round(pr, 2),
                            "runs_std": round(float(ens_out["runs_std"][idx_p]), 2),
                            "pi90_low": round(max(0.0, pr - PI90_HALFWIDTH), 1),
                            "pi90_high": round(pr + PI90_HALFWIDTH, 1),
                            "actual_runs": int(tr["runs_scored"]) if tr is not None else int(v6_df.iloc[idx_p]["runs_scored"]),
                            "pred_wkts": round(pw, 2),
                            "wkts_std": round(float(ens_out["wkts_std"][idx_p]), 3),
                            "actual_wkts": int(tr["wickets_credited"]) if tr is not None else int(v6_df.iloc[idx_p]["wickets_credited"]),
                            "composite_rating": round(float(norm_scores[idx_p]), 1),
                            "top_opp_attention": tops,
                        })

                return self._send_json({
                    "info": df_to_records(info_df)[0],
                    "innings": df_to_records(innings_df),
                    "batting": df_to_records(batting_df),
                    "bowling": df_to_records(bowling_df),
                    "balls": df_to_records(balls_df),
                    "features_v6": df_to_records(v6_df),
                    "h2h_edges": df_to_records(h2h_df),
                    "exp6_predictions": exp6_preds,
                    "graph_stats": {"nodes": len(v6_df), "opponent_edges": int(n_opp_edges), "teammate_edges": 0},
                })

            if path == "/api/table":
                name = qget("name", "dim_match")
                q = qget("q")
                match_id_f = qget("match_id")
                fmt_f = qget("format")
                page = max(1, int(qget("page", "1")))
                limit = min(200, max(1, int(qget("limit", "40"))))
                offset = (page - 1) * limit
                export_fmt = qget("export")

                if name in DUCKDB_TABLES:
                    src_expr = name
                elif name in PARQUET_VIEWS:
                    src_expr = f"read_parquet('{PARQUET_VIEWS[name]}', hive_partitioning=true)"
                else:
                    return self._send_json({"error": "Unknown table"}, 400)

                with db_lock:
                    schema_df = con.execute(f"DESCRIBE SELECT * FROM {src_expr}").df()
                    cols = schema_df["column_name"].tolist()
                    schema = df_to_records(schema_df[["column_name", "column_type"]])

                    where = ["1=1"]
                    if match_id_f and "match_id" in cols:
                        where.append(f"CAST(match_id AS VARCHAR) = '{sql_escape(match_id_f)}'")
                    if fmt_f and "match_format" in cols:
                        where.append(f"UPPER(CAST(match_format AS VARCHAR)) = UPPER('{sql_escape(fmt_f)}')")
                    if q:
                        qe = sql_escape(q)
                        text_cols = [c for c, t in zip(schema_df["column_name"], schema_df["column_type"]) if "VARCHAR" in str(t) or "DATE" in str(t)][:8]
                        if text_cols:
                            ors = " OR ".join([f"COALESCE(CAST({c} AS VARCHAR), '') ILIKE '%{qe}%'" for c in text_cols])
                            where.append(f"({ors})")
                    where_sql = " AND ".join(where)

                    total = con.execute(f"SELECT COUNT(*) FROM {src_expr} WHERE {where_sql}").fetchone()[0]
                    if export_fmt == "csv":
                        df = con.execute(f"SELECT * FROM {src_expr} WHERE {where_sql} LIMIT 5000").df()
                        buf = io.StringIO()
                        df.to_csv(buf, index=False)
                        csv_bytes = buf.getvalue().encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "text/csv; charset=utf-8")
                        self.send_header("Content-Disposition", f'attachment; filename="{name}.csv"')
                        self.send_header("Content-Length", str(len(csv_bytes)))
                        self.end_headers()
                        self.wfile.write(csv_bytes)
                        return

                    df = con.execute(f"SELECT * FROM {src_expr} WHERE {where_sql} LIMIT {limit} OFFSET {offset}").df()
                return self._send_json({"table": name, "total": int(total), "page": page, "limit": limit, "schema": schema, "rows": df_to_records(df)})

            if path == "/api/players":
                q = qget("q")
                nat = qget("nationality")
                page = max(1, int(qget("page", "1")))
                limit = min(100, max(1, int(qget("limit", "30"))))
                offset = (page - 1) * limit
                where = ["1=1"]
                if nat:
                    where.append(f"nationality = '{sql_escape(nat)}'")
                if q:
                    qe = sql_escape(q)
                    where.append(f"(canonical_name ILIKE '%{qe}%' OR COALESCE(full_name,'') ILIKE '%{qe}%' OR player_id ILIKE '%{qe}%')")
                where_sql = " AND ".join(where)
                with db_lock:
                    total = con.execute(f"SELECT COUNT(*) FROM read_parquet('{ENRICHED_PLAYER_PARQUET}') WHERE {where_sql}").fetchone()[0]
                    df = con.execute(f"""
                        WITH caps AS (
                            SELECT player_id, COUNT(DISTINCT match_id) AS matches
                            FROM fact_match_participation
                            WHERE in_starting_xi = TRUE
                            GROUP BY player_id
                        )
                        SELECT e.player_id, e.canonical_name, e.full_name, e.nationality,
                               e.batting_hand, e.bowling_style, e.current_role, e.observed_historical_role,
                               COALESCE(c.matches, 0) AS matches
                        FROM read_parquet('{ENRICHED_PLAYER_PARQUET}') e
                        LEFT JOIN caps c ON e.player_id = c.player_id
                        WHERE {where_sql.replace('nationality', 'e.nationality').replace('canonical_name', 'e.canonical_name').replace('full_name', 'e.full_name').replace('player_id', 'e.player_id')}
                        ORDER BY COALESCE(c.matches, 0) DESC, e.canonical_name ASC
                        LIMIT {limit} OFFSET {offset}
                    """).df()
                return self._send_json({"total": int(total), "page": page, "limit": limit, "players": df_to_records(df)})

            if path.startswith("/api/player/"):
                pid = sql_escape(urllib.parse.unquote(path.split("/api/player/", 1)[1]))
                before_date = qget("before_date", "2099-12-31")
                target_fmt = qget("format", "ODI")
                fmt_id = Config.FORMAT_MAP.get(target_fmt, 1)
                seq_sql_cols = ", ".join(SEQ_COLS)
                ctx_sql_cols = ", ".join(CTX_COLS)

                with db_lock:
                    bio = con.execute(f"SELECT * FROM read_parquet('{ENRICHED_PLAYER_PARQUET}') WHERE player_id = '{pid}'").df()
                    if len(bio) == 0:
                        return self._send_json({"error": "Player not found"}, 404)
                    career = con.execute(f"""
                        SELECT match_format, COUNT(DISTINCT match_id) AS matches,
                               SUM(COALESCE(runs_scored,0)) AS runs,
                               SUM(COALESCE(balls_faced,0)) AS balls,
                               ROUND(AVG(COALESCE(strike_rate,0)), 2) AS avg_sr,
                               SUM(COALESCE(wickets_credited,0)) AS wickets,
                               ROUND(AVG(CASE WHEN overs_bowled > 0 THEN economy_rate END), 2) AS avg_econ,
                               MAX(runs_scored) AS high_score
                        FROM read_parquet('{V6_PM_PARQUET}')
                        WHERE player_id = '{pid}'
                        GROUP BY match_format ORDER BY match_format
                    """).df()
                    ratings = con.execute(f"""
                        SELECT match_format, r_bat, rd_bat, r_bowl, rd_bowl, r_allround, vorp_rating, inferred_role, last_match_date
                        FROM read_parquet('{RATING_CURR_PARQUET}', hive_partitioning=true)
                        WHERE player_id = '{pid}'
                    """).df()
                    hist_df = con.execute(f"""
                        SELECT match_id, CAST(start_date AS VARCHAR) AS start_date, match_format,
                               opposition_team, canonical_venue_name AS venue_name, enriched_role,
                               {seq_sql_cols}, {ctx_sql_cols}
                        FROM read_parquet('{V6_PM_PARQUET}')
                        WHERE player_id = '{pid}' AND CAST(start_date AS VARCHAR) < '{sql_escape(before_date)}'
                        ORDER BY start_date ASC, match_id ASC
                    """).df()

                recent15_raw, recent15_scaled = [], []
                ctx_summary = []
                same_fmt_count = 0
                if len(hist_df) > 0:
                    hist_df["format_idx"] = hist_df["match_format"].map(Config.FORMAT_MAP).fillna(2).astype(np.int64)
                    for col in SEQ_COLS + CTX_COLS:
                        hist_df[col] = pd.to_numeric(hist_df[col], errors="coerce").fillna(0.0).astype(np.float32)

                    hf_cnt = min(len(hist_df[hist_df["format_idx"] == fmt_id]), SEQ_LEN // 2)
                    same_fmt_count = int(hf_cnt)
                    comb = _build_hybrid_slice(hist_df, fmt_id, SEQ_LEN)

                    raw_arr = comb[SEQ_COLS].values.astype(np.float32)
                    z_arr = _scale_matrix(raw_arr, SC0["seq_center"], SC0["seq_scale"], SC0["scaler_type"])
                    recent15_raw = df_to_records(comb[["start_date", "match_format", "opposition_team", "venue_name"] + SEQ_COLS])
                    for idx, row in comb.iterrows():
                        srec = {
                            "start_date": str(row["start_date"])[:10],
                            "match_format": row["match_format"],
                            "opposition_team": row["opposition_team"],
                            "slot_tag": "Same-Fmt" if int(row["format_idx"]) == fmt_id else "Cross-Fmt",
                        }
                        for j, col in enumerate(SEQ_COLS):
                            srec[col] = round(float(z_arr[idx, j]), 3)
                        recent15_scaled.append(srec)

                    last_r = hist_df.iloc[-1]
                    ctx_raw_v = last_r[CTX_COLS].values.astype(np.float32)
                    ctx_scaled_v = _scale_matrix(ctx_raw_v, SC0["ctx_center"], SC0["ctx_scale"], SC0["scaler_type"])
                    for j, col in enumerate(CTX_COLS):
                        ctx_summary.append({
                            "feature": col,
                            "raw": round(float(ctx_raw_v[j]), 4),
                            "scaled": round(float(ctx_scaled_v[j]), 3),
                        })

                return self._send_json({
                    "bio": df_to_records(bio)[0],
                    "career": df_to_records(career),
                    "ratings": df_to_records(ratings),
                    "target_format": target_fmt,
                    "hybrid_meta": {"total_rows": len(recent15_raw), "same_format_rows": same_fmt_count, "seq_len": SEQ_LEN},
                    "recent15_raw": recent15_raw,
                    "recent15_scaled": recent15_scaled,
                    "context_41": ctx_summary,
                })

            if path == "/api/exp6_overview":
                abl_f = _read_json_safe(EXP6_ABL_FEAT_JSON, {})
                abl_h = _read_json_safe(EXP6_ABL_H2H_JSON, {})
                tuning = _read_json_safe(EXP6_TUNING_JSON, {})
                rolling = _read_json_safe(EXP6_ROLLING_JSON, {})
                return self._send_json({
                    "eval": EXP6_EVAL,
                    "ablation_features": abl_f,
                    "ablation_h2h_losses": abl_h,
                    "tuning": tuning,
                    "rolling": rolling,
                })

            if path == "/api/exp6_matches":
                cache = _read_json_safe(EXP6_INDIA_130_JSON, {})
                if not cache:
                    return self._send_json({"error": "Run generate_dashboard_cache.py first"}, 404)
                fmt_f = qget("format")
                out_f = qget("outcome")
                fixtures = cache.get("fixtures", [])
                if fmt_f:
                    fixtures = [x for x in fixtures if x["format"] == fmt_f]
                if out_f:
                    fixtures = [x for x in fixtures if x["outcome"] == out_f]
                return self._send_json({
                    "summary": EXP6_EVAL.get("stage2_selection_benchmark", {}),
                    "fixtures": fixtures,
                })

            if path == "/api/optimize_team":
                fmt = qget("format", "ODI")
                target_size = int(qget("target_size", "11"))
                pool_mode = qget("pool_mode", "active_pool")
                pool_exp = qget("pool_exp", "caps5")
                synergy_weight = float(qget("synergy_weight", "0.0"))
                before_date = qget("before_date", "2026-12-05")
                opponent = qget("opponent", "Sri Lanka")
                filter_inj = qget("filter_inj", "1") == "1"
                strict_bounds = qget("strict", "1") == "1"

                defaults = PlayingXIOptimizer.standard_bcci_rules(fmt, target_size)
                def _qint(key, default_val):
                    raw = qget(key, "")
                    return int(raw) if raw != "" else int(default_val)

                min_spec_batters = _qint("min_spec_batters", defaults["min_spec_batters"])
                max_spec_batters = _qint("max_spec_batters", defaults["max_spec_batters"])
                min_keepers = _qint("min_keepers", defaults["min_keepers"])
                max_keepers = _qint("max_keepers", defaults["max_keepers"])
                min_allrounders = _qint("min_allrounders", defaults["min_allrounders"])
                max_allrounders = _qint("max_allrounders", defaults["max_allrounders"])
                min_spec_bowlers = _qint("min_spec_bowlers", defaults["min_spec_bowlers"])
                max_spec_bowlers = _qint("max_spec_bowlers", defaults["max_spec_bowlers"])
                k_pace = _qint("k_pace", defaults["k_pace"])
                k_spin = _qint("k_spin", defaults["k_spin"])
                min_bowlers = _qint("min_bowlers", defaults["min_bowlers"])
                min_batters = _qint("min_batters", defaults["min_batters"])

                if pool_mode == "sl_2026_official":
                    sub_pool = INDIA_POOL.pool_df[INDIA_POOL.pool_df["player_id"].isin(SL_2026_OFFICIAL_SET)].copy()
                    if filter_inj:
                        sub_pool = sub_pool[
                            sub_pool.apply(lambda r: INDIA_POOL.is_player_available(r["canonical_name"], before_date, fmt), axis=1)
                        ].copy()
                    cand_df = sub_pool.reset_index(drop=True)
                else:
                    ref_yr = max(2021, int(before_date[:4]) - 3)
                    dyn_since = f"{ref_yr}-01-01"
                    min_caps = 10 if pool_exp == "caps10" else (5 if pool_exp == "caps5" else 1)
                    active_india = INDIA_POOL.get_active_india_pool(active_india_since=dyn_since, min_india_matches=min_caps)
                    if pool_exp == "fmt_played":
                        with db_lock:
                            fmt_pids = set(
                                r[0] for r in con.execute(
                                    f"SELECT DISTINCT player_id FROM read_parquet('{V6_PM_PARQUET}') WHERE team_name='India' AND match_format='{sql_escape(fmt)}' AND CAST(start_date AS VARCHAR) >= '{sql_escape(dyn_since)}' AND CAST(start_date AS VARCHAR) < '{sql_escape(before_date)}'"
                                ).fetchall()
                            )
                        active_india = active_india[active_india["player_id"].isin(fmt_pids)].copy()
                    if filter_inj:
                        active_india = active_india[
                            active_india.apply(lambda r: INDIA_POOL.is_player_available(r["canonical_name"], before_date, fmt), axis=1)
                        ].copy()
                    active_india = active_india.sort_values(["india_matches", "last_india_date"], ascending=[False, False])
                    role_quotas = {"BATTER": 14, "WICKETKEEPER": 6, "ALLROUNDER": 10, "PACE_BOWLER": 14, "SPIN_BOWLER": 8}
                    cand_df = pd.concat(
                        [active_india[active_india["tactical_role"] == r].head(q) for r, q in role_quotas.items()]
                    ).drop_duplicates("player_id").reset_index(drop=True)

                if len(cand_df) < target_size:
                    return self._send_json({"error": f"Only {len(cand_df)} candidate players available for target size {target_size}."}, 400)

                # Pull most recent opponent Starting XI before_date (same format first, fallback any format) for real H2H graph!
                opp_pids, opp_names, opp_match_info = [], [], None
                if opponent and opponent != "NONE":
                    opp_esc = sql_escape(opponent)
                    bdate_esc = sql_escape(before_date)
                    with db_lock:
                        opp_mid_df = con.execute(f"""
                            SELECT match_id, match_format, CAST(start_date AS VARCHAR) AS start_date
                            FROM read_parquet('{V6_PM_PARQUET}')
                            WHERE team_name = '{opp_esc}' AND CAST(start_date AS VARCHAR) < '{bdate_esc}'
                            ORDER BY CASE WHEN match_format = '{sql_escape(fmt)}' THEN 0 ELSE 1 END ASC, start_date DESC
                            LIMIT 1
                        """).df()
                        if len(opp_mid_df) > 0:
                            ref_mid = str(opp_mid_df.iloc[0]["match_id"])
                            opp_match_info = f"{opponent} XI from {str(opp_mid_df.iloc[0]['start_date'])[:10]} ({opp_mid_df.iloc[0]['match_format']}, match {ref_mid})"
                            opp_df = con.execute(f"""
                                SELECT f.player_id, pm.canonical_name
                                FROM read_parquet('{V6_PM_PARQUET}') f
                                JOIN dim_player_master pm ON f.player_id = pm.player_id
                                WHERE f.match_id = '{sql_escape(ref_mid)}' AND f.team_name = '{opp_esc}'
                                ORDER BY COALESCE(f.batting_position_clean, 99)
                                LIMIT 11
                            """).df()
                            opp_pids = opp_df["player_id"].tolist()
                            opp_names = opp_df["canonical_name"].tolist()

                n_ind = len(cand_df)
                cand_pids = cand_df["player_id"].tolist()
                cand_names = cand_df["canonical_name"].tolist()
                all_pids = cand_pids + opp_pids
                all_names = cand_names + opp_names
                all_teams = ["India"] * n_ind + [opponent or "Opponent"] * len(opp_pids)

                seqs_s, ctxs_s, roles, _ = _fetch_v6_inputs(all_pids, before_date, fmt, target_match_id=None)
                ei, ea, pair_meta, n_opp_edges = _fetch_bipartite_edges(all_pids, all_teams, before_date, match_id=None)
                ens_out = _score_bipartite_ensemble(seqs_s, ctxs_s, roles, fmt, ei, ea)

                raw_val = ens_out["raw_val"][:n_ind]
                ratings = 50.0 + (raw_val - raw_val.min()) / (raw_val.max() - raw_val.min() + 1e-6) * 45.0
                ind_emb = ens_out["mean_emb"][:n_ind]
                lhb = torch.tensor(cand_df["is_lhb"].values)
                bc = [{"PACE": 1, "SPIN": 2, "NONE": 0}.get(c, 0) for c in cand_df["bowling_class"].values]
                S = EXP6_MODELS[0][1].extract_synergy_matrix(ind_emb, lhb, bc).numpy()

                pr_ind = ens_out["pred_runs"][:n_ind]
                pr_std = ens_out["runs_std"][:n_ind]
                pw_ind = ens_out["pred_wkts"][:n_ind]
                pw_std = ens_out["wkts_std"][:n_ind]

                cand_df["pred_runs"] = np.round(pr_ind, 1)
                cand_df["runs_std"] = np.round(pr_std, 2)
                cand_df["pi90_low"] = np.round(np.maximum(0.0, pr_ind - PI90_HALFWIDTH), 1)
                cand_df["pi90_high"] = np.round(pr_ind + PI90_HALFWIDTH, 1)
                cand_df["pred_wkts"] = np.round(pw_ind, 2)
                cand_df["wkts_std"] = np.round(pw_std, 3)
                cand_df["model_rating"] = np.round(ratings, 1)
                cand_df["in_official_squad"] = cand_df["player_id"].isin(SL_2026_OFFICIAL_SET)

                top_attn_by_pid = {}
                if len(opp_pids) > 0:
                    for idx_p in range(n_ind):
                        top_attn_by_pid[cand_pids[idx_p]] = _top_incoming_attention(
                            idx_p, all_pids, all_names, all_teams, ens_out, pair_meta, top_k=2
                        )
                cand_df["top_h2h_attn"] = [top_attn_by_pid.get(p, []) for p in cand_pids]

                opt = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=synergy_weight)
                res = opt.solve(
                    format_name=fmt,
                    target_size=target_size,
                    k_pace=k_pace,
                    k_spin=k_spin,
                    min_keepers=min_keepers,
                    max_keepers=max_keepers,
                    min_spec_batters=min_spec_batters,
                    max_spec_batters=max_spec_batters,
                    min_allrounders=min_allrounders,
                    max_allrounders=max_allrounders,
                    min_spec_bowlers=min_spec_bowlers,
                    max_spec_bowlers=max_spec_bowlers,
                    min_bowlers=min_bowlers,
                    min_batters=min_batters,
                    adaptive_clamp=not strict_bounds,
                )
                if res is None or (strict_bounds and not res.get("success", False)):
                    return self._send_json({"error": res.get("error", "Infeasible MILP constraints") if res else "Not enough candidates"}, 400)

                sel_cols = [
                    "player_id", "canonical_name", "tactical_role", "bowling_class",
                    "pred_runs", "runs_std", "pi90_low", "pi90_high",
                    "pred_wkts", "wkts_std", "model_rating", "in_official_squad", "top_h2h_attn",
                ]
                sel = res["selected_xi"][sel_cols]
                all_cands_sorted = cand_df[sel_cols].sort_values("model_rating", ascending=False)
                official_overlap = int(sel["in_official_squad"].sum())
                return self._send_json({
                    "model_used": f"Exp 6 3-Seed BipartiteV6_GRU_GATCN (Role-MILP λ={synergy_weight:.2f})",
                    "pool_mode": pool_mode,
                    "candidate_pool_size": int(n_ind),
                    "opponent_context": opp_match_info or "No opponent nodes selected (self-loop inference)",
                    "graph_edges": int(n_opp_edges),
                    "pi90_halfwidth": round(PI90_HALFWIDTH, 2),
                    "objective_value": round(res["objective_value"], 2),
                    "total_synergy": round(res["total_synergy"], 2),
                    "role_tally": res.get("role_tally", {}),
                    "official_squad_overlap": official_overlap,
                    "selected": df_to_records(sel),
                    "all_candidates": df_to_records(all_cands_sorted),
                })

            return self._send_json({"error": "Not found"}, 404)
        except Exception as e:
            return self._send_json({"error": str(e)}, 500)


def main():
    port = int(os.environ.get("PORT", "8505"))
    server = ThreadingHTTPServer(("127.0.0.1", port), DashboardHandler)
    print(f"CricEngine AI Exp 6 Explorer running at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
