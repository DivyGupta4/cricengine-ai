import os
import sys
import duckdb
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.config import Config

class IndiaPlayerPool:
    """
    Candidate pool of Indian players eligible for national selection across
    Tests, ODIs, and T20Is, categorized into:
    - WICKETKEEPER
    - BATTER (Top/Middle order)
    - ALLROUNDER (Pace / Spin)
    - PACE_BOWLER
    - SPIN_BOWLER
    """
    def __init__(self):
        self.con = duckdb.connect()
        self.pool_df = self._load_pool()

    def _load_pool(self):
        query = f"""
            WITH player_stats AS (
                SELECT 
                    player_id,
                    COUNT(DISTINCT match_id) as career_matches,
                    MAX(start_date) as last_played_date,
                    SUM(COALESCE(runs_scored, 0)) as career_runs,
                    SUM(COALESCE(wickets_credited, 0)) as career_wickets,
                    SUM(COALESCE(stumpings_taken, 0)) as career_stumpings,
                    SUM(COALESCE(catches_taken, 0)) as career_catches,
                    AVG(COALESCE(strike_rate, 0)) as career_sr,
                    AVG(COALESCE(economy_rate, 0)) as career_econ,
                    MODE(primary_role) as primary_role,
                    MODE(batting_hand) as raw_batting_hand,
                    MODE(pace_spin_class) as raw_bowling_class
                FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
                WHERE team_name = 'India' 
                   OR competition_name IN ('Indian Premier League', 'Syed Mushtaq Ali Trophy')
                GROUP BY player_id
            )
            SELECT 
                m.player_id,
                m.canonical_name,
                m.full_name,
                COALESCE(m.nationality, 'India') as nationality,
                COALESCE(s.raw_batting_hand, m.batting_hand, 'Right-hand bat') as batting_hand,
                COALESCE(m.bowling_style, 'Unknown') as bowling_style,
                s.primary_role,
                s.raw_bowling_class,
                s.career_matches,
                s.last_played_date,
                s.career_runs,
                s.career_wickets,
                s.career_stumpings,
                s.career_catches,
                s.career_sr,
                s.career_econ
            FROM read_parquet('{Config.ENRICHMENT_PATH}/dim_player_master_enriched.parquet') m
            JOIN player_stats s ON m.player_id = s.player_id
            WHERE m.nationality = 'India'
            ORDER BY s.career_matches DESC
        """
        df = self.con.execute(query).df()
        
        # Specific known keepers set
        known_keepers = {
            "MS Dhoni", "RR Pant", "KL Rahul", "SV Samson", "Ishan Kishan",
            "KD Karthik", "WP Saha", "PA Patel", "Jitesh Sharma", "KS Bharat",
            "Dhruv Jurel", "Anuj Rawat", "Prabhsimran Singh", "Abishek Porel"
        }
        
        # Clean tactical role logic
        def get_role(row):
            name = str(row['canonical_name'])
            stumpings = row['career_stumpings']
            runs = row['career_runs']
            wkts = row['career_wickets']
            matches = max(row['career_matches'], 1)
            runs_per_match = runs / matches
            wkts_per_match = wkts / matches
            
            # Wicketkeeper
            if name in known_keepers or stumpings >= 5 or ('wicketkeeper' in str(row['primary_role']).lower()):
                return "WICKETKEEPER"
            
            # All-rounder
            if (runs_per_match >= 15.0 and wkts_per_match >= 0.6) or (runs >= 2000 and wkts >= 100):
                return "ALLROUNDER"
                
            # Bowlers
            if wkts_per_match >= 0.7 or (wkts >= 50 and runs_per_match < 15.0):
                b_style = str(row['bowling_style']).lower()
                b_class = str(row['raw_bowling_class']).lower()
                if 'spin' in b_style or 'orthodox' in b_style or 'break' in b_style or 'spin' in b_class:
                    return "SPIN_BOWLER"
                else:
                    return "PACE_BOWLER"
                    
            # Batters
            return "BATTER"

        df['tactical_role'] = df.apply(get_role, axis=1)
        
        # Bowling category: PACE, SPIN, or NONE
        def get_bowling_class(row):
            if row['tactical_role'] == "PACE_BOWLER":
                return "PACE"
            if row['tactical_role'] == "SPIN_BOWLER":
                return "SPIN"
            b_style = str(row['bowling_style']).lower()
            b_class = str(row['raw_bowling_class']).lower()
            if 'spin' in b_style or 'break' in b_style or 'spin' in b_class:
                return "SPIN"
            elif 'fast' in b_style or 'medium' in b_style or 'pace' in b_class:
                return "PACE"
            return "NONE"
            
        df['bowling_class'] = df.apply(get_bowling_class, axis=1)
        df['is_lhb'] = df['batting_hand'].str.lower().str.contains('left')
        
        return df

    def get_candidate_pool(self, min_career_matches=5, active_since="2018-01-01"):
        """Returns filtered active candidates for match selection."""
        filtered = self.pool_df[
            (self.pool_df['career_matches'] >= min_career_matches) &
            (pd.to_datetime(self.pool_df['last_played_date']) >= pd.to_datetime(active_since))
        ].copy()
        return filtered

if __name__ == "__main__":
    pool = IndiaPlayerPool()
    candidates = pool.get_candidate_pool(min_career_matches=10, active_since="2020-01-01")
    print(f"Total eligible Indian candidates: {len(candidates)}")
    print("\nRole distribution:")
    print(candidates['tactical_role'].value_counts())
    print("\nTop 15 candidates:")
    print(candidates[['canonical_name', 'tactical_role', 'bowling_class', 'is_lhb', 'career_matches']].head(15))
