import os
import sys
import json
import time
import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), ".")))
from src.config import Config


def generate_reconciliation_report(con):
    """Section 5.1 & 5.2 Reconciliation: Participation (200,709) vs v3b (199,704 XI) vs Replacements (825)."""
    pm_glob = f"{Config.FEATURE_STORE_V3B}/player_match/**/*.parquet"
    v3b_part_pq = f"{Config.ENRICHMENT_V3B}/fact_match_participation_v3b.parquet"
    rh_glob = f"{Config.RATING_STORE_V4}/player_rating_history/**/*.parquet"

    duck_roles = con.execute("SELECT participation_role, in_starting_xi, COUNT(*) AS cnt FROM fact_match_participation GROUP BY 1, 2 ORDER BY 3 DESC").df().to_dict(orient="records")
    v3b_roles = con.execute(f"SELECT participation_role, in_starting_xi, COUNT(*) AS cnt FROM read_parquet('{v3b_part_pq}') GROUP BY 1, 2 ORDER BY 3 DESC").df().to_dict(orient="records")

    recon_matrix = con.execute(f"""
        SELECT fmp.participation_role AS duck_role, fmp.in_starting_xi AS duck_xi,
               v3b.participation_role AS v3b_role, v3b.in_starting_xi AS v3b_xi, COUNT(*) AS cnt
        FROM fact_match_participation fmp
        JOIN read_parquet('{v3b_part_pq}') v3b ON fmp.participation_id = v3b.participation_id
        GROUP BY 1, 2, 3, 4 ORDER BY 5 DESC
    """).df().to_dict(orient="records")

    non_xi_vs_rep = con.execute(f"""
        WITH non_xi AS (
            SELECT match_id, player_id, participation_role, batted_flag, bowled_flag, fielded_flag
            FROM read_parquet('{v3b_part_pq}') WHERE in_starting_xi = FALSE
        ),
        rep AS (
            SELECT DISTINCT match_id, in_player_id, replacement_reason FROM fact_match_replacement
        )
        SELECT
            COALESCE(n.participation_role, 'IN_STARTING_XI_OR_OTHER') AS non_xi_role,
            COALESCE(r.replacement_reason, 'NO_REPLACEMENT_RECORD') AS replacement_reason,
            COUNT(*) AS cnt,
            SUM(CASE WHEN n.batted_flag OR n.bowled_flag OR n.fielded_flag THEN 1 ELSE 0 END) AS active_count
        FROM non_xi n
        FULL OUTER JOIN rep r ON n.match_id = r.match_id AND n.player_id = r.in_player_id
        GROUP BY 1, 2 ORDER BY 3 DESC
    """).df().to_dict(orient="records")

    rating_integrity = con.execute(f"""
        SELECT
            COUNT(*) AS total_snapshots,
            SUM(CASE WHEN TRY_CAST(last_match_date AS DATE) > TRY_CAST(as_of_date AS DATE) THEN 1 ELSE 0 END) AS future_last_match_violations,
            SUM(CASE WHEN TRY_CAST(as_of_date AS DATE) IS NULL THEN 1 ELSE 0 END) AS invalid_dates
        FROM read_parquet('{rh_glob}', hive_partitioning=true)
    """).fetchone()

    runout_audit = con.execute(f"""
        SELECT
            (SELECT COUNT(DISTINCT dismissal_id) FROM fact_delivery_dismissal WHERE dismissal_kind = 'run out') AS unique_runout_dismissals,
            (SELECT COUNT(*) FROM fact_delivery_dismissal d JOIN fact_dismissal_fielder f ON d.dismissal_id = f.dismissal_id WHERE d.dismissal_kind = 'run out') AS total_fielder_involvement_rows,
            (SELECT SUM(runouts_involved) FROM read_parquet('{pm_glob}', hive_partitioning=true)) AS player_match_runouts_involved_sum
    """).fetchone()

    report = {
        "duckdb_participation_roles": duck_roles,
        "enrichment_v3b_roles": v3b_roles,
        "duckdb_vs_v3b_reconciliation": recon_matrix,
        "non_xi_1005_vs_replacement_825": non_xi_vs_rep,
        "bayesian_rating_temporal_integrity": {
            "total_snapshots": int(rating_integrity[0]),
            "future_last_match_violations": int(rating_integrity[1]),
            "invalid_dates": int(rating_integrity[2]),
        },
        "fielding_runout_reconciliation": {
            "unique_runout_dismissals": int(runout_audit[0]),
            "total_fielder_involvement_rows_incl_subs": int(runout_audit[1]),
            "player_match_credited_involvements_excl_subs": int(runout_audit[2]),
        },
    }
    with open(Config.V6_RECONCILIATION_JSON, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"    -> Reconciliation & integrity report saved to {Config.V6_RECONCILIATION_JSON}")
    return report


def main():
    t0 = time.time()
    os.makedirs(Config.V6_DATA_DIR, exist_ok=True)
    con = duckdb.connect(Config.CANONICAL_DB_PATH, read_only=True)

    print("=" * 78)
    print("  EXP 6 DATA INTEGRITY RECONCILIATION & FEATURE STORE v6 BUILDER")
    print("=" * 78)

    print("[1/6] Running Participation / Replacement / Bayesian Rating / Fielding Audits...")
    generate_reconciliation_report(con)

    # ------------------------------------------------------------------
    # STEP 2: Format-Accurate Over Phases (Fixing broken ODI labels in fact_ball_by_ball!)
    #         T20: 0-5 PP, 6-14 Mid, 15-19 Death
    #         ODI: 0-9 PP, 10-39 Mid, 40-49 Death
    #         Test: 0-19 New Ball, 20-79 Worn Ball, 80+ Old/2nd New Ball
    #         Strictly excludes SUPER_OVER deliveries!
    # ------------------------------------------------------------------
    print("[2/6] Aggregating 4,383,008 regulation deliveries using format-accurate over phases...")
    norm_phase_case = """
        CASE
            WHEN dm.match_format = 'T20' THEN
                CASE WHEN b.over_num <= 5 THEN 'PP' WHEN b.over_num <= 14 THEN 'MID' ELSE 'DEATH' END
            WHEN dm.match_format = 'ODI' THEN
                CASE WHEN b.over_num <= 9 THEN 'PP' WHEN b.over_num <= 39 THEN 'MID' ELSE 'DEATH' END
            ELSE
                CASE WHEN b.over_num <= 19 THEN 'PP' WHEN b.over_num <= 79 THEN 'MID' ELSE 'DEATH' END
        END
    """

    phase_bat_sql = f"""
        WITH reg_balls AS (
            SELECT
                b.match_id, b.batter_id, b.runs_batter, b.is_legal_delivery, b.wides,
                {norm_phase_case} AS norm_phase
            FROM fact_ball_by_ball b
            JOIN fact_innings i ON b.innings_id = i.innings_id
            JOIN dim_match dm ON b.match_id = dm.match_id
            WHERE i.is_super_over = FALSE AND b.match_phase != 'SUPER_OVER'
        )
        SELECT
            match_id,
            batter_id AS player_id,
            COUNT(*) FILTER (WHERE runs_batter = 1 AND is_legal_delivery) * 100.0 / NULLIF(COUNT(*) FILTER (WHERE wides = 0), 0) AS singles_pct,
            COUNT(*) FILTER (WHERE runs_batter IN (2, 3) AND is_legal_delivery) * 100.0 / NULLIF(COUNT(*) FILTER (WHERE wides = 0), 0) AS twos_threes_pct,
            SUM(runs_batter) FILTER (WHERE norm_phase = 'PP') AS pp_bat_runs,
            SUM(runs_batter) FILTER (WHERE norm_phase = 'PP') * 100.0 / NULLIF(COUNT(*) FILTER (WHERE norm_phase = 'PP' AND wides = 0), 0) AS pp_bat_sr,
            SUM(runs_batter) FILTER (WHERE norm_phase = 'MID') AS mid_bat_runs,
            SUM(runs_batter) FILTER (WHERE norm_phase = 'MID') * 100.0 / NULLIF(COUNT(*) FILTER (WHERE norm_phase = 'MID' AND wides = 0), 0) AS mid_bat_sr,
            SUM(runs_batter) FILTER (WHERE norm_phase = 'DEATH') AS death_bat_runs,
            SUM(runs_batter) FILTER (WHERE norm_phase = 'DEATH') * 100.0 / NULLIF(COUNT(*) FILTER (WHERE norm_phase = 'DEATH' AND wides = 0), 0) AS death_bat_sr
        FROM reg_balls
        GROUP BY match_id, batter_id
    """

    phase_bowl_sql = f"""
        WITH reg_balls AS (
            SELECT
                b.match_id, b.bowler_id,
                b.runs_batter + b.wides + b.noballs AS bowler_runs,
                b.is_legal_delivery,
                COALESCE(d.bowler_credited, FALSE) AS bowler_wkt,
                {norm_phase_case} AS norm_phase
            FROM fact_ball_by_ball b
            JOIN fact_innings i ON b.innings_id = i.innings_id
            JOIN dim_match dm ON b.match_id = dm.match_id
            LEFT JOIN fact_delivery_dismissal d ON b.ball_id = d.ball_id
            WHERE i.is_super_over = FALSE AND b.match_phase != 'SUPER_OVER'
        )
        SELECT
            match_id,
            bowler_id AS player_id,
            SUM(CASE WHEN bowler_wkt THEN 1 ELSE 0 END) FILTER (WHERE norm_phase = 'PP') AS pp_bowl_wkts,
            SUM(bowler_runs) FILTER (WHERE norm_phase = 'PP') * 6.0 / NULLIF(COUNT(*) FILTER (WHERE norm_phase = 'PP' AND is_legal_delivery), 0) AS pp_bowl_econ,
            SUM(CASE WHEN bowler_wkt THEN 1 ELSE 0 END) FILTER (WHERE norm_phase = 'MID') AS mid_bowl_wkts,
            SUM(bowler_runs) FILTER (WHERE norm_phase = 'MID') * 6.0 / NULLIF(COUNT(*) FILTER (WHERE norm_phase = 'MID' AND is_legal_delivery), 0) AS mid_bowl_econ,
            SUM(CASE WHEN bowler_wkt THEN 1 ELSE 0 END) FILTER (WHERE norm_phase = 'DEATH') AS death_bowl_wkts,
            SUM(bowler_runs) FILTER (WHERE norm_phase = 'DEATH') * 6.0 / NULLIF(COUNT(*) FILTER (WHERE norm_phase = 'DEATH' AND is_legal_delivery), 0) AS death_bowl_econ
        FROM reg_balls
        GROUP BY match_id, bowler_id
    """

    # ------------------------------------------------------------------
    # STEP 3: Build Master Player-Match Table + Rolling, Format-Career,
    #         Venue History, 3 CA-HBSS Ranking Pillars (ASOF < start_date),
    #         and Explicit Outcome Separation (No player_age_at_match!)
    # ------------------------------------------------------------------
    print("[3/6] Computing point-in-time career, venue, rolling, context & 3 ranking pillars...")
    pm_glob = f"{Config.FEATURE_STORE_V3B}/player_match/**/*.parquet"
    cf_glob = f"{Config.FEATURE_STORE_V3B}/contextual_features/**/*.parquet"
    rm_glob = f"{Config.FEATURE_STORE_V3B}/rolling_match/**/*.parquet"
    rt_glob = f"{Config.FEATURE_STORE_V3B}/rolling_time/**/*.parquet"
    rh_glob = f"{Config.RATING_STORE_V4}/player_rating_history/**/*.parquet"
    en_pq = f"{Config.ENRICHMENT_V3B}/dim_player_master_enriched.parquet"
    opp_bat_pq = f"{Config.FEATURE_STORE_V3B}/contextual_baselines/opposition_batting_baselines.parquet"
    opp_bowl_pq = f"{Config.FEATURE_STORE_V3B}/contextual_baselines/opposition_bowling_baselines.parquet"

    full_query = f"""
        WITH phase_bat AS ({phase_bat_sql}),
        phase_bowl AS ({phase_bowl_sql}),
        rm10 AS (
            SELECT player_id, match_id, matches_in_window AS m_w10,
                   decayed_batting_sr AS decayed_batting_sr_w10,
                   decayed_economy_rate AS decayed_economy_rate_w10,
                   mean_batting_load AS mean_batting_load_w10,
                   mean_bowling_load AS mean_bowling_load_w10,
                   days_since_last_match
            FROM read_parquet('{rm_glob}', hive_partitioning=true)
            WHERE window_size = 10
        ),
        rm20 AS (
            SELECT player_id, match_id, matches_in_window AS m_w20,
                   shrunk_batting_sr AS shrunk_batting_sr_w20,
                   shrunk_economy_rate AS shrunk_economy_rate_w20,
                   rolling_batting_avg AS rolling_batting_avg_w20,
                   rolling_bowling_sr AS rolling_bowling_sr_w20
            FROM read_parquet('{rm_glob}', hive_partitioning=true)
            WHERE window_size = 20
        ),
        rt90 AS (
            SELECT player_id, match_id, COALESCE(matches_in_window, 0)::FLOAT AS matches_last_90d
            FROM read_parquet('{rt_glob}', hive_partitioning=true)
            WHERE window_days = 90
        ),
        rt365 AS (
            SELECT player_id, match_id, COALESCE(matches_in_window, 0)::FLOAT AS matches_last_365d
            FROM read_parquet('{rt_glob}', hive_partitioning=true)
            WHERE window_days = 365
        ),
        rh AS (
            SELECT
                player_id, UPPER(match_format) AS fmt_up, TRY_CAST(as_of_date AS DATE) AS rating_date,
                r_bat, rd_bat, recent_form_bat,
                r_bowl, rd_bowl, recent_form_bowl,
                r_field, rd_field, r_allround, vorp_rating, observations_count
            FROM read_parquet('{rh_glob}', hive_partitioning=true)
        ),
        raw_pm AS (
            SELECT
                pm.player_id, pm.match_id, dm.match_format, UPPER(dm.match_format) AS fmt_up,
                dm.start_date, CAST(strftime(dm.start_date, '%Y') AS INTEGER) AS year,
                dm.competition_name, COALESCE(dm.competition_tier, 2)::FLOAT AS competition_tier,
                pm.team_name, pm.opposition_team,
                COALESCE(pm.canonical_venue_name, pm.venue_name) AS canonical_venue_name,
                -- Evaluation metadata kept strictly separate from inputs
                dmc.outcome_winner, COALESCE(dmc.outcome_result, 'normal') AS outcome_result,
                COALESCE(dmc.win_by_type, 'normal') AS win_by_type,
                COALESCE(ep.current_role, pm.primary_role) AS enriched_role,
                pm.runs_scored, pm.balls_faced, pm.dismissals_count, pm.batting_position,
                pm.has_batted, pm.has_bowled, pm.has_fielded, pm.runs_conceded, pm.legal_balls_bowled,
                pm.strike_rate, pm.boundary_fours, pm.boundary_sixes, pm.boundary_pct, pm.dot_pct_faced,
                pm.is_dismissed, pm.overs_bowled, pm.wickets_credited, pm.economy_rate, pm.bowling_strike_rate,
                pm.dot_balls_bowled, pm.boundaries_conceded, pm.maiden_overs,
                pm.catches_taken, pm.stumpings_taken, pm.runouts_involved, pm.total_fielding_involvements,
                pm.batting_load, pm.bowling_load, pm.allrounder_balance_index
            FROM read_parquet('{pm_glob}', hive_partitioning=true) pm
            JOIN dim_match dm ON pm.match_id = dm.match_id
            LEFT JOIN dim_match_context dmc ON pm.match_id = dmc.match_id
            LEFT JOIN read_parquet('{en_pq}') ep ON pm.player_id = ep.player_id
            WHERE pm.in_starting_xi = TRUE
        ),
        -- Strict point-in-time historical windows (< current start_date using preceding rows ordered by start_date, match_id;
        -- Note: to prevent same-day T20 leakage, we aggregate by player+start_date first where exact day matters, or use ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING for distinct match days)
        pm_with_priors AS (
            SELECT
                r.*,
                -- Prior format-specific cumulative stats (strictly BEFORE current match)
                COALESCE(COUNT(*) OVER w_fmt_prior, 0)::FLOAT AS fmt_career_matches,
                COALESCE(SUM(CASE WHEN has_batted THEN COALESCE(runs_scored, 0) ELSE 0 END) OVER w_fmt_prior, 0.0) AS prior_fmt_runs,
                COALESCE(SUM(CASE WHEN has_batted THEN COALESCE(dismissals_count, 0) ELSE 0 END) OVER w_fmt_prior, 0.0) AS prior_fmt_outs,
                COALESCE(SUM(CASE WHEN has_batted THEN COALESCE(balls_faced, 0) ELSE 0 END) OVER w_fmt_prior, 0.0) AS prior_fmt_balls_bat,
                COALESCE(SUM(CASE WHEN has_bowled THEN COALESCE(runs_conceded, 0) ELSE 0 END) OVER w_fmt_prior, 0.0) AS prior_fmt_rc,
                COALESCE(SUM(CASE WHEN has_bowled THEN COALESCE(legal_balls_bowled, 0) ELSE 0 END) OVER w_fmt_prior, 0.0) AS prior_fmt_balls_bowl,
                -- Prior typical batting position (last 10 batted innings before target match)
                COALESCE(AVG(CASE WHEN has_batted THEN batting_position END) OVER w_all_10_prior, 6.0)::FLOAT AS pre_typical_batting_pos,
                -- Prior batting consistency (std of runs over last 10 prior matches)
                COALESCE(STDDEV_POP(COALESCE(runs_scored, 0)) OVER w_all_10_prior, 0.0)::FLOAT AS bat_runs_std_w10,
                -- Prior player-at-venue history (strictly before current match)
                COALESCE(COUNT(*) OVER w_venue_prior, 0)::FLOAT AS prior_venue_matches,
                COALESCE(AVG(CASE WHEN has_batted THEN COALESCE(runs_scored, 0) END) OVER w_venue_prior, 0.0)::FLOAT AS venue_player_prior_avg_runs
            FROM raw_pm r
            WINDOW
                w_fmt_prior AS (PARTITION BY player_id, fmt_up ORDER BY start_date ASC RANGE BETWEEN INTERVAL '100 years' PRECEDING AND INTERVAL '1 day' PRECEDING),
                w_all_10_prior AS (PARTITION BY player_id ORDER BY start_date ASC RANGE BETWEEN INTERVAL '365 days' PRECEDING AND INTERVAL '1 day' PRECEDING),
                w_venue_prior AS (PARTITION BY player_id, canonical_venue_name ORDER BY start_date ASC RANGE BETWEEN INTERVAL '100 years' PRECEDING AND INTERVAL '1 day' PRECEDING)
        ),
        pm_enriched AS (
            SELECT
                p.player_id, p.match_id, p.match_format, p.fmt_up, p.start_date, p.year,
                p.competition_name, p.competition_tier, p.team_name, p.opposition_team, p.canonical_venue_name,
                p.outcome_winner, p.outcome_result, p.win_by_type, p.enriched_role,
                -- Group 1: Batting (12)
                COALESCE(p.runs_scored, 0)::FLOAT AS runs_scored,
                COALESCE(p.balls_faced, 0)::FLOAT AS balls_faced,
                COALESCE(p.strike_rate, 0.0)::FLOAT AS strike_rate,
                COALESCE(p.boundary_fours, 0)::FLOAT AS boundary_fours,
                COALESCE(p.boundary_sixes, 0)::FLOAT AS boundary_sixes,
                COALESCE(p.boundary_pct, 0.0)::FLOAT AS boundary_pct,
                COALESCE(p.dot_pct_faced, 0.0)::FLOAT AS dot_pct_faced,
                COALESCE(pb.singles_pct, 0.0)::FLOAT AS singles_pct,
                COALESCE(pb.twos_threes_pct, 0.0)::FLOAT AS twos_threes_pct,
                CASE WHEN p.is_dismissed THEN 1.0 ELSE 0.0 END::FLOAT AS is_dismissed,
                COALESCE(p.batting_position, 11)::FLOAT AS batting_position_clean,
                CASE WHEN p.has_batted THEN 1.0 ELSE 0.0 END::FLOAT AS has_batted_num,
                -- Group 2A: Phase Batting (6, format-accurate)
                COALESCE(pb.pp_bat_runs, 0)::FLOAT AS pp_bat_runs,
                COALESCE(pb.pp_bat_sr, 0.0)::FLOAT AS pp_bat_sr,
                COALESCE(pb.mid_bat_runs, 0)::FLOAT AS mid_bat_runs,
                COALESCE(pb.mid_bat_sr, 0.0)::FLOAT AS mid_bat_sr,
                COALESCE(pb.death_bat_runs, 0)::FLOAT AS death_bat_runs,
                COALESCE(pb.death_bat_sr, 0.0)::FLOAT AS death_bat_sr,
                -- Group 1B: Bowling (11)
                COALESCE(p.overs_bowled, 0.0)::FLOAT AS overs_bowled,
                COALESCE(p.legal_balls_bowled, 0)::FLOAT AS legal_balls_bowled,
                COALESCE(p.runs_conceded, 0)::FLOAT AS runs_conceded,
                COALESCE(p.wickets_credited, 0)::FLOAT AS wickets_credited,
                COALESCE(p.economy_rate, 0.0)::FLOAT AS economy_rate,
                COALESCE(p.bowling_strike_rate, 0.0)::FLOAT AS bowling_strike_rate,
                COALESCE(p.dot_balls_bowled, 0)::FLOAT AS dot_balls_bowled,
                COALESCE(p.dot_balls_bowled * 100.0 / NULLIF(p.legal_balls_bowled, 0), 0.0)::FLOAT AS dot_pct_bowled,
                COALESCE(p.boundaries_conceded, 0)::FLOAT AS boundaries_conceded,
                COALESCE(p.maiden_overs, 0)::FLOAT AS maiden_overs,
                CASE WHEN p.has_bowled THEN 1.0 ELSE 0.0 END::FLOAT AS has_bowled_num,
                -- Group 2B: Phase Bowling (6, format-accurate)
                COALESCE(pw.pp_bowl_wkts, 0)::FLOAT AS pp_bowl_wkts,
                COALESCE(pw.pp_bowl_econ, 0.0)::FLOAT AS pp_bowl_econ,
                COALESCE(pw.mid_bowl_wkts, 0)::FLOAT AS mid_bowl_wkts,
                COALESCE(pw.mid_bowl_econ, 0.0)::FLOAT AS mid_bowl_econ,
                COALESCE(pw.death_bowl_wkts, 0)::FLOAT AS death_bowl_wkts,
                COALESCE(pw.death_bowl_econ, 0.0)::FLOAT AS death_bowl_econ,
                -- Group 1C: Fielding Separations & Workload (7)
                COALESCE(p.catches_taken, 0)::FLOAT AS catches_taken,
                COALESCE(p.stumpings_taken, 0)::FLOAT AS stumpings_taken,
                COALESCE(p.runouts_involved, 0)::FLOAT AS runouts_involved,
                CASE WHEN p.has_fielded THEN 1.0 ELSE 0.0 END::FLOAT AS has_fielded_num,
                COALESCE(p.total_fielding_involvements, 0)::FLOAT AS total_fielding_involvements,
                COALESCE(p.batting_load, 0.0)::FLOAT AS batting_load,
                COALESCE(p.bowling_load, 0.0)::FLOAT AS bowling_load,
                COALESCE(p.allrounder_balance_index, 0.0)::FLOAT AS allrounder_balance_index,
                -- Group 3B: Multi-horizon & Sec 4 candidate historical summaries
                COALESCE(rm10.decayed_batting_sr_w10, 0.0)::FLOAT AS decayed_batting_sr_w10,
                COALESCE(rm10.decayed_economy_rate_w10, 0.0)::FLOAT AS decayed_economy_rate_w10,
                COALESCE(rm20.shrunk_batting_sr_w20, 0.0)::FLOAT AS shrunk_batting_sr_w20,
                COALESCE(rm20.shrunk_economy_rate_w20, 0.0)::FLOAT AS shrunk_economy_rate_w20,
                COALESCE(rm20.rolling_batting_avg_w20, 0.0)::FLOAT AS rolling_batting_avg_w20,
                COALESCE(rm20.rolling_bowling_sr_w20, 0.0)::FLOAT AS rolling_bowling_sr_w20,
                COALESCE(rm10.mean_batting_load_w10, 0.0)::FLOAT AS mean_batting_load_w10,
                COALESCE(rm10.mean_bowling_load_w10, 0.0)::FLOAT AS mean_bowling_load_w10,
                CASE WHEN COALESCE(rm10.m_w10, 0) = 0 THEN 1.0 ELSE 0.0 END::FLOAT AS rolling_w10_missing,
                CASE WHEN COALESCE(rm20.m_w20, 0) = 0 THEN 1.0 ELSE 0.0 END::FLOAT AS rolling_w20_missing,
                COALESCE(rt90.matches_last_90d, 0.0)::FLOAT AS matches_last_90d,
                COALESCE(rt365.matches_last_365d, 0.0)::FLOAT AS matches_last_365d,
                LN(1.0 + GREATEST(0, COALESCE(rm10.days_since_last_match, 30)))::FLOAT AS days_since_last_match_log,
                p.pre_typical_batting_pos,
                p.fmt_career_matches,
                ((p.prior_fmt_runs + 20.0 * 1) / GREATEST(p.prior_fmt_outs + 1.0, 1.0))::FLOAT AS fmt_career_bat_avg,
                ((p.prior_fmt_runs + 30.0) * 100.0 / (p.prior_fmt_balls_bat + 30.0))::FLOAT AS fmt_career_bat_sr,
                ((p.prior_fmt_rc + 6.0 * 5.0) * 6.0 / (p.prior_fmt_balls_bowl + 30.0))::FLOAT AS fmt_career_bowl_econ,
                p.bat_runs_std_w10,
                -- Group 4: Venue & Opposition Context
                COALESCE(cf.venue_historical_park_factor, 1.0)::FLOAT AS venue_historical_park_factor,
                COALESCE(cf.opposition_bowling_quality_index, 1.0)::FLOAT AS opposition_bowling_quality_index,
                COALESCE(cf.opposition_batting_quality_index, 1.0)::FLOAT AS opposition_batting_quality_index,
                CASE WHEN cf.is_home_match THEN 1.0 ELSE 0.0 END::FLOAT AS is_home_num,
                CASE WHEN cf.is_neutral_match THEN 1.0 ELSE 0.0 END::FLOAT AS is_neutral_num,
                COALESCE(ob.team_batting_average, 25.0)::FLOAT AS opp_bat_baseline_avg,
                COALESCE(ow.team_economy_rate, 6.0)::FLOAT AS opp_bowl_baseline_econ,
                p.venue_player_prior_avg_runs,
                CASE WHEN p.prior_venue_matches > 0 THEN 1.0 ELSE 0.0 END::FLOAT AS venue_player_has_history
            FROM pm_with_priors p
            LEFT JOIN phase_bat pb ON p.match_id = pb.match_id AND p.player_id = pb.player_id
            LEFT JOIN phase_bowl pw ON p.match_id = pw.match_id AND p.player_id = pw.player_id
            LEFT JOIN rm10 ON p.match_id = rm10.match_id AND p.player_id = rm10.player_id
            LEFT JOIN rm20 ON p.match_id = rm20.match_id AND p.player_id = rm20.player_id
            LEFT JOIN rt90 ON p.match_id = rt90.match_id AND p.player_id = rt90.player_id
            LEFT JOIN rt365 ON p.match_id = rt365.match_id AND p.player_id = rt365.player_id
            LEFT JOIN read_parquet('{cf_glob}', hive_partitioning=true) cf ON p.match_id = cf.match_id AND p.player_id = cf.player_id
            LEFT JOIN read_parquet('{opp_bat_pq}') ob ON p.opposition_team = ob.team_name AND p.match_format = ob.match_format
            LEFT JOIN read_parquet('{opp_bowl_pq}') ow ON p.opposition_team = ow.team_name AND p.match_format = ow.match_format
        )
        SELECT
            e.*,
            -- Group 3A: 3 Separate CA-HBSS Ranking Pillars + Uncertainties (strictly ASOF < start_date)
            COALESCE(r.r_bat, 1000.0)::FLOAT AS pre_r_bat,
            COALESCE(r.rd_bat, 350.0)::FLOAT AS pre_rd_bat,
            COALESCE(r.recent_form_bat, 0.0)::FLOAT AS pre_recent_form_bat,
            COALESCE(r.r_bowl, 1000.0)::FLOAT AS pre_r_bowl,
            COALESCE(r.rd_bowl, 350.0)::FLOAT AS pre_rd_bowl,
            COALESCE(r.recent_form_bowl, 0.0)::FLOAT AS pre_recent_form_bowl,
            COALESCE(r.r_field, 500.0)::FLOAT AS pre_r_field,
            COALESCE(r.rd_field, 350.0)::FLOAT AS pre_rd_field,
            COALESCE(r.r_allround, 0.0)::FLOAT AS pre_r_allround,
            COALESCE(r.vorp_rating, 0.0)::FLOAT AS pre_vorp_rating,
            COALESCE(r.observations_count, 0)::FLOAT AS pre_obs_count,
            CASE WHEN r.r_bat IS NULL THEN 1.0 ELSE 0.0 END::FLOAT AS rating_is_debutant,
            r.rating_date AS prior_rating_as_of_date
        FROM pm_enriched e
        ASOF LEFT JOIN rh r
          ON e.player_id = r.player_id
         AND e.fmt_up = r.fmt_up
         AND e.start_date > r.rating_date
        ORDER BY e.start_date ASC, e.match_id ASC, e.player_id ASC
    """

    con.execute(f"COPY ({full_query}) TO '{Config.V6_PLAYER_MATCH_PARQUET}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    pm_stats = con.execute(f"""
        SELECT COUNT(*), COUNT(DISTINCT match_id),
               SUM(CASE WHEN rating_is_debutant = 0.0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN start_date <= prior_rating_as_of_date THEN 1 ELSE 0 END)
        FROM read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}')
    """).fetchone()
    print(f"    -> Wrote {Config.V6_PLAYER_MATCH_PARQUET}: {pm_stats[0]:,d} rows across {pm_stats[1]:,d} matches | Leak count: {pm_stats[3]}")

    # ------------------------------------------------------------------
    # STEP 4: Rebuild Strictly Pre-Match H2H Graph Edges (Batter -> Bowler)
    #         Using ASOF JOIN (m.start_date > pl.start_date) so H2H edges NEVER
    #         depend on whether two players actually face each other in m.match_id!
    # ------------------------------------------------------------------
    print("[4/6] Rebuilding strict ASOF pre-match H2H edges (independent of today's delivery events)...")
    h2h_query = f"""
        WITH daily_pair AS (
            SELECT
                b.batter_id, b.bowler_id, dm.start_date,
                COUNT(*) FILTER (WHERE b.wides = 0) AS balls_faced_vs,
                SUM(b.runs_batter) AS runs_scored_vs,
                SUM(CASE WHEN d.bowler_credited THEN 1 ELSE 0 END) AS dismissals_vs
            FROM fact_ball_by_ball b
            JOIN fact_innings i ON b.innings_id = i.innings_id
            JOIN dim_match dm ON b.match_id = dm.match_id
            LEFT JOIN fact_delivery_dismissal d ON b.ball_id = d.ball_id
            WHERE i.is_super_over = FALSE AND b.match_phase != 'SUPER_OVER'
            GROUP BY b.batter_id, b.bowler_id, dm.start_date
        ),
        cum_pair AS (
            SELECT
                batter_id, bowler_id, start_date,
                SUM(balls_faced_vs) OVER w AS cum_balls_incl,
                SUM(runs_scored_vs) OVER w AS cum_runs_incl,
                SUM(dismissals_vs) OVER w AS cum_wkts_incl
            FROM daily_pair
            WINDOW w AS (PARTITION BY batter_id, bowler_id ORDER BY start_date ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
        ),
        match_opp_pairs AS (
            SELECT p1.match_id, p1.start_date, p1.player_id AS batter_id, p2.player_id AS bowler_id
            FROM read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}') p1
            JOIN read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}') p2
              ON p1.match_id = p2.match_id AND p1.team_name != p2.team_name
        )
        SELECT
            m.match_id, m.batter_id, m.bowler_id,
            pl.cum_balls_incl::FLOAT AS h2h_balls,
            pl.cum_runs_incl::FLOAT AS h2h_runs,
            pl.cum_wkts_incl::FLOAT AS h2h_wkts,
            LN(1.0 + pl.cum_balls_incl)::FLOAT AS h2h_log_balls,
            ((pl.cum_runs_incl + 30.0) * 100.0 / (pl.cum_balls_incl + 30.0))::FLOAT AS h2h_shrunk_sr,
            ((pl.cum_wkts_incl + 1.0) * 30.0 / (pl.cum_balls_incl + 30.0))::FLOAT AS h2h_shrunk_dismissal_rate,
            (pl.cum_balls_incl / (pl.cum_balls_incl + 30.0))::FLOAT AS h2h_prior_reliability
        FROM match_opp_pairs m
        ASOF JOIN cum_pair pl
          ON m.batter_id = pl.batter_id AND m.bowler_id = pl.bowler_id AND m.start_date > pl.start_date
    """
    con.execute(f"COPY ({h2h_query}) TO '{Config.V6_H2H_PARQUET}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    h2h_cnt = con.execute(f"SELECT COUNT(*), COUNT(DISTINCT match_id) FROM read_parquet('{Config.V6_H2H_PARQUET}')").fetchone()

    # ------------------------------------------------------------------
    # STEP 5: Data Quality Checks & Summary Verification
    # ------------------------------------------------------------------
    print("[5/6] Verifying zero duplicates, zero NaNs/Infs, and fixed ODI phase splits...")
    df = con.execute(f"SELECT * FROM read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}')").df()
    num_cols = df.select_dtypes(include=[np.number]).columns
    nan_inf = {c: int(np.isnan(df[c]).sum() + np.isinf(df[c]).sum()) for c in num_cols if np.isnan(df[c]).sum() + np.isinf(df[c]).sum() > 0}
    dup_cnt = int(len(df) - df[['match_id', 'player_id']].drop_duplicates().shape[0])

    odi_phase_check = con.execute(f"""
        SELECT ROUND(SUM(pp_bat_runs), 0) AS pp_runs,
               ROUND(SUM(mid_bat_runs), 0) AS mid_runs,
               ROUND(SUM(death_bat_runs), 0) AS death_runs
        FROM read_parquet('{Config.V6_PLAYER_MATCH_PARQUET}')
        WHERE match_format = 'ODI'
    """).fetchone()

    audit = {
        "player_match_v6_rows": int(pm_stats[0]),
        "unique_matches": int(pm_stats[1]),
        "seq_feature_count": len(Config.SEQ_FEATURE_COLS),
        "rating_feature_count": len(Config.RATING_COLS),
        "history_summary_count": len(Config.HISTORY_SUMMARY_COLS),
        "match_context_count": len(Config.MATCH_CONTEXT_COLS),
        "total_prematch_context_count": len(Config.PREMATCH_CONTEXT_COLS),
        "edge_feature_count": len(Config.EDGE_FEATURE_COLS),
        "player_age_excluded": "player_age_at_match" not in (Config.SEQ_FEATURE_COLS + Config.PREMATCH_CONTEXT_COLS),
        "prior_rating_coverage_pct": round(pm_stats[2] / pm_stats[0] * 100.0, 2),
        "temporal_leakage_violations": int(pm_stats[3]),
        "duplicate_player_match_rows": dup_cnt,
        "nan_or_inf_columns": nan_inf,
        "odi_fixed_phase_total_runs": {"pp_0_9": int(odi_phase_check[0]), "mid_10_39": int(odi_phase_check[1]), "death_40_49": int(odi_phase_check[2])},
        "h2h_nonempty_edges": int(h2h_cnt[0]),
        "h2h_matches_with_history": int(h2h_cnt[1]),
        "build_seconds": round(time.time() - t0, 2),
    }
    with open(Config.V6_AUDIT_JSON, "w") as f:
        json.dump(audit, f, indent=2, default=str)
    print("[6/6] Audit Summary:", json.dumps(audit, indent=2, default=str))
    con.close()


if __name__ == "__main__":
    main()
