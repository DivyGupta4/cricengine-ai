import os
import sys
import duckdb
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.config import Config

class IndiaPlayerPool:
    """
    Candidate pool of Indian cricketers with career & India-cap statistics,
    clean tactical roles, and point-in-time injury / retirement availability tracking.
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
                    COUNT(DISTINCT CASE WHEN team_name = 'India' THEN match_id END) as india_matches,
                    MAX(start_date) as last_played_date,
                    MAX(CASE WHEN team_name = 'India' THEN start_date END) as last_india_date,
                    SUM(COALESCE(runs_scored, 0)) as career_runs,
                    SUM(COALESCE(wickets_credited, 0)) as career_wickets,
                    SUM(COALESCE(stumpings_taken, 0)) as career_stumpings,
                    SUM(COALESCE(catches_taken, 0)) as career_catches,
                    AVG(COALESCE(strike_rate, 0)) as career_sr,
                    AVG(COALESCE(economy_rate, 0)) as career_econ,
                    MODE(primary_role) as raw_primary_role,
                    MODE(batting_hand) as raw_batting_hand,
                    MODE(pace_spin_class) as raw_pace_spin_class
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
                COALESCE(m.pace_spin_class, s.raw_pace_spin_class, 'Unknown') as pace_spin_class,
                s.career_matches,
                s.india_matches,
                s.last_played_date,
                s.last_india_date,
                s.career_runs,
                s.career_wickets,
                s.career_stumpings,
                s.career_catches,
                s.career_sr,
                s.career_econ
            FROM read_parquet('{Config.ENRICHMENT_PATH}/dim_player_master_enriched.parquet') m
            JOIN player_stats s ON m.player_id = s.player_id
            WHERE m.nationality = 'India'
            ORDER BY s.india_matches DESC, s.career_matches DESC
        """
        df = self.con.execute(query).df()
        
        known_keepers = {
            "MS Dhoni", "RR Pant", "KL Rahul", "SV Samson", "Ishan Kishan",
            "KD Karthik", "WP Saha", "PA Patel", "Jitesh Sharma", "KS Bharat",
            "Dhruv Jurel", "Anuj Rawat", "Prabhsimran Singh", "Abishek Porel"
        }
        
        known_spinners = {
            "R Ashwin", "Kuldeep Yadav", "Washington Sundar", "YS Chahal",
            "AR Patel", "CV Varun", "Ravi Bishnoi", "RA Jadeja", "Shahbaz Ahmed",
            "Mayank Markande", "PP Chawla", "A Mishra", "Harbhajan Singh",
            "R Sai Kishore", "MJ Suthar", "Saransh Jain"
        }
        
        known_pacers = {
            "JJ Bumrah", "Mohammed Shami", "Mohammed Siraj", "Arshdeep Singh",
            "HV Patel", "Avesh Khan", "Mukesh Kumar", "M Prasidh Krishna",
            "Akash Deep", "Harshit Rana", "UT Yadav", "B Kumar", "DL Chahar",
            "Shardul Thakur", "SN Thakur", "Umran Malik", "KK Ahmed", "T Natarajan",
            "Navdeep Saini", "Mayank Yadav", "I Sharma", "Yash Dayal", "Vyshak Vijaykumar",
            "Gurnoor Brar", "Nithish Kumar Reddy", "Nitish Kumar Reddy", "HH Pandya",
            "Hardik Pandya", "S Dube", "Prince Yadav", "MP Yadav", "A Kamboj",
            "Yash Thakur", "TU Deshpande", "Ashok Sharma", "Auqib Nabi"
        }

        known_allrounders = {
            "RA Jadeja", "HH Pandya", "Hardik Pandya", "AR Patel",
            "Washington Sundar", "Shardul Thakur", "SN Thakur", "R Ashwin",
            "S Dube", "Nithish Kumar Reddy", "Nitish Kumar Reddy", "SK Raina",
            "KH Pandya", "V Shankar", "R Parag"
        }
        
        def get_role(row):
            name = str(row['canonical_name'])
            stumpings = row['career_stumpings']
            runs = row['career_runs']
            wkts = row['career_wickets']
            matches = max(row['career_matches'], 1)
            runs_per_match = runs / matches
            wkts_per_match = wkts / matches
            
            if name in known_keepers or stumpings >= 5:
                return "WICKETKEEPER"
            
            if name in known_allrounders:
                return "ALLROUNDER"

            if name in known_spinners:
                return "SPIN_BOWLER"
                
            if name in known_pacers:
                return "PACE_BOWLER"
                
            if (runs_per_match >= 15.0 and wkts_per_match >= 0.6) or (runs >= 1500 and wkts >= 80 and runs_per_match >= 14.0):
                return "ALLROUNDER"
                
            if wkts_per_match >= 0.7 or (wkts >= 40 and runs_per_match < 15.0):
                b_style = str(row['bowling_style']).lower()
                b_class = str(row['pace_spin_class']).lower()
                if 'spin' in b_style or 'orthodox' in b_style or 'break' in b_style or 'spin' in b_class:
                    return "SPIN_BOWLER"
                else:
                    return "PACE_BOWLER"
                    
            return "BATTER"

        df['tactical_role'] = df.apply(get_role, axis=1)
        
        def get_bowling_class(row):
            name = str(row['canonical_name'])
            role = row['tactical_role']
            # Only bowlers & allrounders count towards team bowling quotas (avoid part-timers like Kohli/Rohit)
            if role in ["BATTER", "WICKETKEEPER"]:
                return "NONE"
            if name in known_spinners or name in {"R Parag", "Khaleel Ahmed", "Washington Sundar"}:
                return "SPIN"
            if name in known_pacers:
                return "PACE"
            if role == "PACE_BOWLER":
                return "PACE"
            if role == "SPIN_BOWLER":
                return "SPIN"
            b_style = str(row['bowling_style']).lower()
            b_class = str(row['pace_spin_class']).lower()
            if 'spin' in b_style or 'break' in b_style or 'orthodox' in b_style or 'spin' in b_class:
                return "SPIN"
            elif 'fast' in b_style or 'medium' in b_style or 'pace' in b_class:
                return "PACE"
            return "NONE"

        df['bowling_class'] = df.apply(get_bowling_class, axis=1)
        df['is_lhb'] = df['batting_hand'].astype(str).str.contains('Left', case=False, na=False)
        return df

    def get_active_india_pool(self, active_india_since="2021-01-01", min_india_matches=1, before_date=None):
        mask = (self.pool_df['india_matches'] >= min_india_matches) & \
               (self.pool_df['last_india_date'].astype(str) >= active_india_since)
        sub = self.pool_df[mask].copy()
        if before_date:
            # Prefer players active before target date (note pool_df has aggregate last_india_date)
            pass
        return sub.reset_index(drop=True)

    def get_all_india_eligible(self, min_career_matches=5):
        mask = (self.pool_df['career_matches'] >= min_career_matches)
        return self.pool_df[mask].copy().reset_index(drop=True)

    def is_player_available(self, canonical_name, match_date, match_format):
        """
        Point-in-time availability filter combining documented injuries,
        retirements, and format-specific sabbatical logs.
        """
        date_str = str(match_date)[:10]
        name = str(canonical_name)
        
        # 1. Mohammed Shami (Ankle surgery post-2023 WC)
        if "Shami" in name and "2023-11-20" <= date_str <= "2025-01-20":
            return False
            
        # 2. Rishabh Pant (Car crash rehabilitation)
        if ("Pant" in name or "RR Pant" in name) and "2022-12-30" <= date_str <= "2024-03-22":
            return False
            
        # 3. Virat Kohli (England Tests Paternity Leave)
        if "Kohli" in name and match_format == "Test" and "2024-01-20" <= date_str <= "2024-03-15":
            return False
            
        # 4. Hardik Pandya (No Test cricket)
        if ("Pandya" in name and "HH" in name or "Hardik" in name) and match_format == "Test":
            return False
            
        # 5. T20I Retirements post June 29, 2024 World Cup Final
        if match_format == "T20" and date_str > "2024-06-29":
            if any(n in name for n in ["RG Sharma", "Rohit", "Kohli", "V Kohli", "RA Jadeja", "Jadeja"]):
                return False

        # 6. International Retirements (Ashwin Dec 2024 all formats; Kohli/Rohit Test May 2025; Pujara Aug 2025)
        if date_str > "2024-12-18" and "Ashwin" in name:
            return False
        if date_str > "2024-12-31" and "WP Saha" in name:
            return False
        if match_format == "Test" and date_str > "2025-05-15" and any(n in name for n in ["RG Sharma", "V Kohli"]):
            return False
        if date_str > "2025-08-24" and "CA Pujara" in name:
            return False
            
        # 7. Retired veterans no longer playing for India by 2024
        if name in ["MS Dhoni", "SK Raina", "Harbhajan Singh", "KD Karthik", "AT Rayudu", "S Dhawan", "PP Chawla", "A Mishra", "I Sharma", "UT Yadav"]:
            return False

        # 8. Bumrah workload rest in developmental bilateral T20 series (Zimbabwe tour July 2024)
        if "Bumrah" in name and match_format == "T20" and "2024-07-01" <= date_str <= "2024-07-20":
            return False
            
        return True
