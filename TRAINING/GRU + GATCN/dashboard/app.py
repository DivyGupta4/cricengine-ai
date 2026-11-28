import os
import sys
import json
import csv
import io
import threading
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import duckdb
import numpy as np
import pandas as pd
import torch

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "curated", "cricengine.duckdb")
FEATURE_PARQUET = os.path.join(DATA_DIR, "feature_store_v3b", "player_match", "**", "*.parquet")
ENRICHED_PLAYER_PARQUET = os.path.join(DATA_DIR, "enrichment_v3b", "dim_player_master_enriched.parquet")
RATING_CURR_PARQUET = os.path.join(DATA_DIR, "rating_store_v4", "player_rating_current", "**", "*.parquet")
RATING_HIST_PARQUET = os.path.join(DATA_DIR, "rating_store_v4", "player_rating_history", "**", "*.parquet")
VORP_PARQUET = os.path.join(DATA_DIR, "predictive_store_v4c", "player_match_vorp", "**", "*.parquet")
EXP4_JSON = os.path.join(BASE_DIR, "experiments", "04_india_winloss_availability_optimizer", "results", "winloss_availability_benchmark.json")
EXP5_DIR = os.path.join(BASE_DIR, "experiments", "05_scaled_bipartite_gru_gatcn")
EXP5_CKPT = os.path.join(EXP5_DIR, "checkpoints", "best_bipartite_scaled.pt")
CKPT_PATH = os.path.join(BASE_DIR, "experiments", "03_full_scale_training", "checkpoints", "best_gru_gatcn_100epochs.pt")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

import importlib.util
sys.path.insert(0, os.path.join(BASE_DIR, "experiments", "04_india_winloss_availability_optimizer"))
from src.india_pool import IndiaPlayerPool
from src.optimizer import PlayingXIOptimizer
from src.model import MultiFormat_GRU_GATCN

_spec5 = importlib.util.spec_from_file_location("exp5_model", os.path.join(EXP5_DIR, "src", "model.py"))
_mod5 = importlib.util.module_from_spec(_spec5)
_spec5.loader.exec_module(_mod5)
BipartiteScaled_GRU_GATCN = _mod5.BipartiteScaled_GRU_GATCN

FEATURE_COLS = [
    "runs_scored", "balls_faced", "strike_rate", "boundary_pct", "dot_pct_faced",
    "overs_bowled", "runs_conceded", "wickets_credited", "economy_rate", "bowling_strike_rate",
    "catches_taken", "total_fielding_involvements", "batting_load", "bowling_load",
    "allrounder_balance_index", "player_age_at_match",
]

DUCKDB_TABLES = [
    "dim_match", "dim_match_context", "dim_player_master",
    "fact_ball_by_ball", "fact_delivery_dismissal", "fact_dismissal_fielder",
    "fact_innings", "fact_match_official", "fact_match_participation",
    "fact_match_replacement", "fact_pairwise_synergy_matrix",
    "player_source_identity", "data_quality_results", "data_source_manifest"
]

PARQUET_VIEWS = {
    "enrichment_v3b.dim_player_master_enriched": ENRICHED_PLAYER_PARQUET,
    "feature_store_v3b.player_match": FEATURE_PARQUET,
    "rating_store_v4.player_rating_current": RATING_CURR_PARQUET,
    "rating_store_v4.player_rating_history": RATING_HIST_PARQUET,
    "predictive_store_v4c.player_match_vorp": VORP_PARQUET,
}

db_lock = threading.Lock()
con = duckdb.connect(DB_PATH, read_only=True)

# Load scaler stats if available for Z-score inspection
scaler_mean, scaler_std = None, None
if os.path.exists(CKPT_PATH):
    try:
        ckpt = torch.load(CKPT_PATH, map_location="cpu", weights_only=False)
        scaler_mean = ckpt["scaler_stats"]["mean"]
        scaler_std = ckpt["scaler_stats"]["std"]
    except Exception:
        pass


def df_to_records(df):
    records = []
    for row in df.to_dict(orient="records"):
        clean = {}
        for k, v in row.items():
            if v is None:
                clean[k] = None
            elif isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
                clean[k] = None
            elif hasattr(v, "isoformat"):
                clean[k] = str(v)[:10] if "00:00:00" in str(v) else str(v)
            elif isinstance(v, (np.integer,)):
                clean[k] = int(v)
            elif isinstance(v, (np.floating,)):
                clean[k] = round(float(v), 4)
            elif isinstance(v, (np.bool_,)):
                clean[k] = bool(v)
            else:
                clean[k] = v
        records.append(clean)
    return records


def sql_escape(val):
    return str(val).replace("'", "''")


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
                        table_counts.append({"name": vname, "kind": "Parquet Store", "rows": int(cnt)})
                    formats = [r[0] for r in con.execute("SELECT DISTINCT match_format FROM dim_match ORDER BY 1").fetchall()]
                    teams = [r[0] for r in con.execute("SELECT DISTINCT team_1 FROM dim_match UNION SELECT DISTINCT team_2 FROM dim_match ORDER BY 1").fetchall()]
                    years = [str(r[0]) for r in con.execute("SELECT DISTINCT strftime(start_date, '%Y') AS y FROM dim_match WHERE start_date IS NOT NULL ORDER BY y DESC").fetchall()]
                return self._send_json({"tables": table_counts, "formats": formats, "teams": teams, "years": years, "feature_cols": FEATURE_COLS})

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
                match_id = sql_escape(urllib.parse.unquote(path.split("/api/match/", 1)[1]))
                with db_lock:
                    info_df = con.execute(f"""
                        SELECT m.*, c.venue_name, c.city, c.toss_winner, c.toss_decision,
                               c.outcome_winner, c.outcome_result, c.win_by_type, c.win_by_margin, c.event_name, c.match_number
                        FROM dim_match m LEFT JOIN dim_match_context c ON m.match_id = c.match_id
                        WHERE m.match_id = '{match_id}'
                    """).df()
                    if len(info_df) == 0:
                        return self._send_json({"error": "Match not found"}, 404)

                    innings_df = con.execute(f"SELECT * FROM fact_innings WHERE match_id = '{match_id}' ORDER BY innings_num").df()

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
                            WHERE b.match_id = '{match_id}'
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
                            WHERE d.match_id = '{match_id}'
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
                            WHERE b.match_id = '{match_id}'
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
                        WHERE b.match_id = '{match_id}'
                        ORDER BY b.innings_num, b.over_num, b.delivery_num
                        LIMIT 1500
                    """).df()

                    features_df = con.execute(f"""
                        SELECT pm.canonical_name, f.team_name, f.in_starting_xi, f.batting_position,
                               {", ".join([f"f.{c}" for c in FEATURE_COLS])}
                        FROM read_parquet('{FEATURE_PARQUET}', hive_partitioning=true) f
                        JOIN dim_player_master pm ON f.player_id = pm.player_id
                        WHERE f.match_id = '{match_id}'
                        ORDER BY f.team_name, COALESCE(f.batting_position, 99)
                    """).df()

                return self._send_json({
                    "info": df_to_records(info_df)[0],
                    "innings": df_to_records(innings_df),
                    "batting": df_to_records(batting_df),
                    "bowling": df_to_records(bowling_df),
                    "balls": df_to_records(balls_df),
                    "features": df_to_records(features_df),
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
                        FROM read_parquet('{FEATURE_PARQUET}', hive_partitioning=true)
                        WHERE player_id = '{pid}' AND in_starting_xi = TRUE
                        GROUP BY match_format ORDER BY match_format
                    """).df()
                    ratings = con.execute(f"""
                        SELECT match_format, r_bat, rd_bat, r_bowl, rd_bowl, r_allround, vorp_rating, inferred_role, last_match_date
                        FROM read_parquet('{RATING_CURR_PARQUET}', hive_partitioning=true)
                        WHERE player_id = '{pid}'
                    """).df()
                    recent5 = con.execute(f"""
                        SELECT match_id, CAST(start_date AS VARCHAR) AS start_date, match_format, opposition_team, venue_name,
                               {", ".join(FEATURE_COLS)}
                        FROM read_parquet('{FEATURE_PARQUET}', hive_partitioning=true)
                        WHERE player_id = '{pid}' AND in_starting_xi = TRUE AND CAST(start_date AS VARCHAR) < '{sql_escape(before_date)}'
                        ORDER BY start_date DESC LIMIT 5
                    """).df().iloc[::-1].reset_index(drop=True)

                recent5_recs = df_to_records(recent5)
                recent5_z = []
                if scaler_mean is not None and len(recent5) > 0:
                    raw_arr = recent5[FEATURE_COLS].apply(lambda c: c.astype(float)).fillna(0.0).values.astype(np.float32)
                    z_arr = (raw_arr - scaler_mean) / scaler_std
                    for idx, row in recent5.iterrows():
                        z_rec = {"start_date": str(row["start_date"])[:10], "match_format": row["match_format"], "opposition_team": row["opposition_team"]}
                        for j, col in enumerate(FEATURE_COLS):
                            z_rec[col] = round(float(z_arr[idx, j]), 3)
                        recent5_z.append(z_rec)

                return self._send_json({
                    "bio": df_to_records(bio)[0],
                    "career": df_to_records(career),
                    "ratings": df_to_records(ratings),
                    "recent5_raw": recent5_recs,
                    "recent5_z": recent5_z
                })

            if path == "/api/exp4_matches":
                if not os.path.exists(EXP4_JSON):
                    return self._send_json({"error": "Run Experiment 4 first"}, 404)
                with open(EXP4_JSON, "r") as f:
                    d = json.load(f)
                fmt_f = qget("format")
                out_f = qget("outcome")
                fixtures = d.get("all_fixtures", d.get("sample_fixtures", []))
                if fmt_f:
                    fixtures = [x for x in fixtures if x["format"] == fmt_f]
                if out_f:
                    fixtures = [x for x in fixtures if x["outcome"] == out_f]
                return self._send_json({
                    "summary": d.get("overall_summary", {}),
                    "format_summary": d.get("format_summary", {}),
                    "win_vs_loss": d.get("win_vs_loss_analysis", {}),
                    "fixtures": fixtures
                })

            if path == "/api/optimize_team":
                fmt = qget("format", "ODI")
                target_size = int(qget("target_size", "11"))
                k_pace = int(qget("k_pace", "3"))
                k_spin = int(qget("k_spin", "2"))
                min_keepers = int(qget("min_keepers", "1"))
                min_bowlers = int(qget("min_bowlers", "5"))
                synergy_weight = float(qget("synergy_weight", "0.35"))
                before_date = qget("before_date", "2026-10-25")
                filter_inj = qget("filter_inj", "1") == "1"

                pool = IndiaPlayerPool()
                active_india = pool.get_active_india_pool(active_india_since="2021-01-01", min_india_matches=1)
                role_quotas = {"BATTER": 10, "WICKETKEEPER": 4, "ALLROUNDER": 7, "PACE_BOWLER": 9, "SPIN_BOWLER": 6}
                cand_df = pd.concat([active_india[active_india["tactical_role"] == r].head(q) for r, q in role_quotas.items()]).drop_duplicates("player_id").reset_index(drop=True)
                if filter_inj:
                    cand_df = cand_df[cand_df.apply(lambda r: pool.is_player_available(r["canonical_name"], before_date, fmt), axis=1)].copy().reset_index(drop=True)

                use_exp5 = os.path.exists(EXP5_CKPT)
                m_ckpt = torch.load(EXP5_CKPT if use_exp5 else CKPT_PATH, map_location="cpu", weights_only=False)
                sm, ss = m_ckpt["scaler_stats"]["mean"], m_ckpt["scaler_stats"]["std"]

                if use_exp5:
                    mdl = BipartiteScaled_GRU_GATCN(input_dim=16, format_emb_dim=32, gru_hidden_dim=128, gru_num_layers=2, gat_hidden_dim=128, gat_heads=8)
                else:
                    mdl = MultiFormat_GRU_GATCN(input_dim=16, format_emb_dim=16, gru_hidden_dim=64, gru_num_layers=2, gat_hidden_dim=64, gat_heads=4)
                mdl.load_state_dict(m_ckpt["model_state_dict"])
                mdl.eval()

                N = len(cand_df)
                pids_str = ", ".join([f"'{p}'" for p in cand_df["player_id"].values])
                with db_lock:
                    hdf = con.execute(f"""
                        SELECT player_id, start_date, {", ".join(FEATURE_COLS)}
                        FROM read_parquet('{FEATURE_PARQUET}', hive_partitioning=true)
                        WHERE in_starting_xi = TRUE AND player_id IN ({pids_str}) AND CAST(start_date AS VARCHAR) < '{sql_escape(before_date)}'
                        ORDER BY start_date ASC
                    """).df()
                for col in FEATURE_COLS:
                    hdf[col] = pd.to_numeric(hdf[col], errors="coerce").fillna(0.0).astype(np.float32)
                hdf[FEATURE_COLS] = ((hdf[FEATURE_COLS].values - sm) / ss).astype(np.float32)

                seqs = np.zeros((N, 5, 16), dtype=np.float32)
                for i, r in cand_df.iterrows():
                    sub = hdf[hdf["player_id"] == r["player_id"]][FEATURE_COLS].values[-5:]
                    if len(sub) > 0:
                        seqs[i, 5 - len(sub):] = sub

                fmt_map = {"Test": 0, "ODI": 1, "T20": 2}
                ei = torch.empty((2, 0), dtype=torch.long) if use_exp5 else torch.tensor(np.stack([np.repeat(np.arange(N), N), np.tile(np.arange(N), N)]), dtype=torch.long)
                with torch.no_grad():
                    rat, pr_z, pw_z, emb = mdl(torch.tensor(seqs), torch.tensor(fmt_map.get(fmt, 1), dtype=torch.long), ei)
                    lhb = torch.tensor(cand_df["is_lhb"].values)
                    bc = [{"PACE": 1, "SPIN": 2, "NONE": 0}.get(c, 0) for c in cand_df["bowling_class"].values]
                    S = mdl.extract_synergy_matrix(emb, lhb, bc).numpy()
                    pr_raw = pr_z.numpy() * ss[0] + sm[0]
                    pw_raw = pw_z.numpy() * ss[7] + sm[7]
                    raw_val = (0.5 * (pr_raw + 20.0 * pw_raw) + 0.5 * rat.numpy() * 20.0) if use_exp5 else (pr_raw + 20.0 * pw_raw)
                    ratings = 50.0 + (raw_val - raw_val.min()) / (raw_val.max() - raw_val.min() + 1e-6) * 45.0

                cand_df["pred_runs"] = np.round(pr_raw, 1)
                cand_df["pred_wkts"] = np.round(pw_raw, 2)
                cand_df["model_rating"] = np.round(ratings, 1)
                opt = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=synergy_weight)
                res = opt.solve(format_name=fmt, target_size=target_size, k_pace=k_pace, k_spin=k_spin, min_keepers=min_keepers, min_bowlers=min_bowlers)
                sel = res["selected_xi"][["player_id", "canonical_name", "tactical_role", "bowling_class", "pred_runs", "pred_wkts", "model_rating"]]
                return self._send_json({
                    "model_used": "Exp 5 Scaled Bipartite GRU+GATCN" if use_exp5 else "Exp 3 GRU+GATCN",
                    "candidate_pool_size": int(N),
                    "objective_value": round(res["objective_value"], 2),
                    "total_synergy": round(res["total_synergy"], 2),
                    "selected": df_to_records(sel),
                    "all_candidates": df_to_records(cand_df[["canonical_name", "tactical_role", "bowling_class", "pred_runs", "pred_wkts", "model_rating"]].sort_values("model_rating", ascending=False))
                })

            return self._send_json({"error": "Not found"}, 404)
        except Exception as e:
            return self._send_json({"error": str(e)}, 500)


def main():
    port = int(os.environ.get("PORT", "8505"))
    server = ThreadingHTTPServer(("127.0.0.1", port), DashboardHandler)
    print(f"CricEngine AI Data Explorer running at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
