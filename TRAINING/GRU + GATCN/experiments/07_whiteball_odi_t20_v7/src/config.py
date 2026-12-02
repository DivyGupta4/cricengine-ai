import os
import torch


class Config:
    DEVICE = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    SEED = 42

    PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    DATA_DIR = os.path.join(PROJECT_ROOT, "data")
    CANONICAL_DB_PATH = os.path.join(DATA_DIR, "curated", "cricengine.duckdb")
    FEATURE_STORE_V3B = os.path.join(DATA_DIR, "feature_store_v3b")
    FEATURE_STORE_PATH = FEATURE_STORE_V3B
    RATING_STORE_V4 = os.path.join(DATA_DIR, "rating_store_v4")
    ENRICHMENT_V3B = os.path.join(DATA_DIR, "enrichment_v3b")
    ENRICHMENT_PATH = ENRICHMENT_V3B

    EXP7_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    V7_DATA_DIR = os.path.join(EXP7_ROOT, "data_v7")
    V7_PLAYER_MATCH_PARQUET = os.path.join(V7_DATA_DIR, "player_match_v7.parquet")
    V7_H2H_PARQUET = os.path.join(V7_DATA_DIR, "matchup_h2h_v7.parquet")
    V7_AUDIT_JSON = os.path.join(V7_DATA_DIR, "data_audit_v7.json")

    CHECKPOINT_DIR = os.path.join(EXP7_ROOT, "checkpoints")
    RESULTS_DIR = os.path.join(EXP7_ROOT, "results")

    # White-ball formats ONLY (Test format completely removed)
    SUPPORTED_FORMATS = ["ODI", "T20"]
    FORMAT_MAP = {"ODI": 0, "T20": 1}
    ROLE_MAP = {
        "UNKNOWN": 0,
        "Specialist Batter": 1,
        "Opening Batter": 1,
        "Top-Order Batter": 1,
        "Middle-Order Batter": 1,
        "Wicketkeeper": 2,
        "All-Rounder": 3,
        "Bowling All-Rounder": 3,
        "Batting All-Rounder": 3,
        "Pace Bowler": 4,
        "Fast Bowler": 4,
        "Spin Bowler": 5,
    }

    BASE_15_COLS = [
        "runs_scored", "balls_faced", "strike_rate", "boundary_pct", "dot_pct_faced",
        "overs_bowled", "runs_conceded", "wickets_credited", "economy_rate", "bowling_strike_rate",
        "catches_taken", "total_fielding_involvements", "batting_load", "bowling_load",
        "allrounder_balance_index",
    ]

    SEQ_FEATURE_COLS = [
        "runs_scored", "balls_faced", "strike_rate", "boundary_fours", "boundary_sixes",
        "boundary_pct", "dot_pct_faced", "singles_pct", "twos_threes_pct",
        "is_dismissed", "batting_position_clean", "has_batted_num",
        "pp_bat_runs", "pp_bat_sr", "mid_bat_runs", "mid_bat_sr", "death_bat_runs", "death_bat_sr",
        "overs_bowled", "legal_balls_bowled", "runs_conceded", "wickets_credited",
        "economy_rate", "bowling_strike_rate", "dot_balls_bowled", "dot_pct_bowled",
        "boundaries_conceded", "maiden_overs", "has_bowled_num",
        "pp_bowl_wkts", "pp_bowl_econ", "mid_bowl_wkts", "mid_bowl_econ", "death_bowl_wkts", "death_bowl_econ",
        "catches_taken", "stumpings_taken", "runouts_involved", "has_fielded_num",
        "batting_load", "bowling_load", "allrounder_balance_index",
    ]

    RATING_COLS = [
        "pre_r_bat", "pre_rd_bat", "pre_recent_form_bat",
        "pre_r_bowl", "pre_rd_bowl", "pre_recent_form_bowl",
        "pre_r_field", "pre_rd_field",
        "pre_r_allround", "pre_vorp_rating", "pre_obs_count", "rating_is_debutant",
    ]

    HISTORY_SUMMARY_COLS = [
        "decayed_batting_sr_w10", "decayed_economy_rate_w10",
        "shrunk_batting_sr_w20", "shrunk_economy_rate_w20",
        "rolling_batting_avg_w20", "rolling_bowling_sr_w20",
        "mean_batting_load_w10", "mean_bowling_load_w10",
        "rolling_w10_missing", "rolling_w20_missing",
        "matches_last_90d", "matches_last_365d", "days_since_last_match_log",
        "pre_typical_batting_pos", "fmt_career_matches",
        "fmt_career_bat_avg", "fmt_career_bat_sr", "fmt_career_bowl_econ",
        "bat_runs_std_w10",
    ]

    MATCH_CONTEXT_COLS = [
        "venue_historical_park_factor", "opposition_bowling_quality_index",
        "opposition_batting_quality_index", "is_home_num", "is_neutral_num",
        "competition_tier", "opp_bat_baseline_avg", "opp_bowl_baseline_econ",
        "venue_player_prior_avg_runs", "venue_player_has_history",
    ]

    PREMATCH_CONTEXT_COLS = RATING_COLS + HISTORY_SUMMARY_COLS + MATCH_CONTEXT_COLS

    EDGE_FEATURE_COLS = [
        "is_self_loop",
        "has_h2h_history",
        "dir_is_batter_to_bowler",
        "h2h_log_balls",
        "h2h_shrunk_sr",
        "h2h_shrunk_dismissal_rate",
        "h2h_prior_reliability",
    ]
