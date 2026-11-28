import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds

class PlayingXIOptimizer:
    """
    Constrained Playing XI Optimization Engine for the Indian Cricket Team.
    
    Solves the Mixed-Integer Linear Program (MILP):
        max_{z}  sum_i z_i * R_i + sum_{i < j} 2 * S_ij * w_ij
        
    Subject to:
        1. sum_i z_i = 11                               (Exactly 11 players)
        2. sum_{i in Keepers} z_i >= 1                  (At least 1 Wicketkeeper)
        3. sum_{i in Specialist Bowlers} z_i >= 3       (At least 3 dedicated frontline bowlers)
        4. sum_{i in Bowlers+Allrounders} z_i >= 5      (At least 5 viable bowling options)
        5. sum_{i in Pace} z_i >= k_pace                (Venue Pace allocation)
        6. sum_{i in Spin} z_i >= k_spin                (Venue Spin allocation)
        7. sum_{i in Batters+Keepers+AR} z_i >= 6       (Batting depth)
        8. sum_{i in Batters} z_i <= 6                  (Prevents top-heavy teams)
        9. McCormick linearization constraints for w_ij:
           w_ij <= z_i,  w_ij <= z_j,  w_ij >= z_i + z_j - 1,  w_ij >= 0
    """
    def __init__(
        self,
        candidate_df: pd.DataFrame,
        ratings: np.ndarray,
        synergy_matrix: np.ndarray,
        synergy_weight: float = 0.35
    ):
        self.candidates = candidate_df.reset_index(drop=True)
        self.ratings = ratings
        self.synergy = synergy_matrix * synergy_weight
        self.N = len(candidate_df)
        
    def solve(
        self,
        format_name: str = "T20I",
        k_pace: int = 3,
        k_spin: int = 2,
        min_keepers: int = 1,
        min_specialist_bowlers: int = 3,
        min_bowlers: int = 5
    ):
        N = self.N
        
        # Candidate indicator vectors
        is_wk = (self.candidates['tactical_role'] == 'WICKETKEEPER').values.astype(float)
        is_specialist_bowler = (self.candidates['tactical_role'].isin(['PACE_BOWLER', 'SPIN_BOWLER'])).values.astype(float)
        is_bowling_option = (self.candidates['tactical_role'].isin(['PACE_BOWLER', 'SPIN_BOWLER', 'ALLROUNDER'])).values.astype(float)
        is_pace = (self.candidates['bowling_class'] == 'PACE').values.astype(float)
        is_spin = (self.candidates['bowling_class'] == 'SPIN').values.astype(float)
        is_batter = (self.candidates['tactical_role'].isin(['BATTER', 'ALLROUNDER', 'WICKETKEEPER'])).values.astype(float)
        is_pure_batter = (self.candidates['tactical_role'] == 'BATTER').values.astype(float)
        
        # Pairs (i, j) for synergy linearization: N*(N-1)//2 pairs
        pairs = []
        for i in range(N):
            for j in range(i + 1, N):
                pairs.append((i, j))
        num_pairs = len(pairs)
        total_vars = N + num_pairs # z_0..z_{N-1}, w_0..w_{num_pairs-1}
        
        # Objective Vector (SciPy minimizes c^T x, so minimize negative objective)
        c = np.zeros(total_vars)
        c[:N] = -self.ratings
        for p_idx, (i, j) in enumerate(pairs):
            c[N + p_idx] = -(self.synergy[i, j] + self.synergy[j, i])
            
        integrality = np.ones(total_vars)
        bounds = Bounds(lb=np.zeros(total_vars), ub=np.ones(total_vars))
        
        lhs_constraints = []
        rhs_lb = []
        rhs_ub = []
        
        # 1. Total players == 11
        row = np.zeros(total_vars)
        row[:N] = 1.0
        lhs_constraints.append(row)
        rhs_lb.append(11.0)
        rhs_ub.append(11.0)
        
        # 2. Wicketkeepers >= min_keepers
        row = np.zeros(total_vars)
        row[:N] = is_wk
        lhs_constraints.append(row)
        rhs_lb.append(float(min_keepers))
        rhs_ub.append(11.0)
        
        # 3. Specialist Bowlers >= min_specialist_bowlers (Frontline attack guarantee)
        row = np.zeros(total_vars)
        row[:N] = is_specialist_bowler
        lhs_constraints.append(row)
        rhs_lb.append(float(min_specialist_bowlers))
        rhs_ub.append(11.0)
        
        # 4. Total Bowling Options (Bowlers + AR) >= min_bowlers
        row = np.zeros(total_vars)
        row[:N] = is_bowling_option
        lhs_constraints.append(row)
        rhs_lb.append(float(min_bowlers))
        rhs_ub.append(11.0)
        
        # 5. Pace allocation >= k_pace
        row = np.zeros(total_vars)
        row[:N] = is_pace
        lhs_constraints.append(row)
        rhs_lb.append(float(k_pace))
        rhs_ub.append(11.0)
        
        # 6. Spin allocation >= k_spin
        row = np.zeros(total_vars)
        row[:N] = is_spin
        lhs_constraints.append(row)
        rhs_lb.append(float(k_spin))
        rhs_ub.append(11.0)
        
        # 7. Batting depth >= 6
        row = np.zeros(total_vars)
        row[:N] = is_batter
        lhs_constraints.append(row)
        rhs_lb.append(6.0)
        rhs_ub.append(11.0)
        
        # 8. Pure Batters <= 5
        row = np.zeros(total_vars)
        row[:N] = is_pure_batter
        lhs_constraints.append(row)
        rhs_lb.append(0.0)
        rhs_ub.append(5.0)
        
        # 9. McCormick linearization constraints for w_ij:
        for p_idx, (i, j) in enumerate(pairs):
            w_col = N + p_idx
            
            # w_ij - z_i <= 0
            row1 = np.zeros(total_vars)
            row1[w_col] = 1.0
            row1[i] = -1.0
            lhs_constraints.append(row1)
            rhs_lb.append(-np.inf)
            rhs_ub.append(0.0)
            
            # w_ij - z_j <= 0
            row2 = np.zeros(total_vars)
            row2[w_col] = 1.0
            row2[j] = -1.0
            lhs_constraints.append(row2)
            rhs_lb.append(-np.inf)
            rhs_ub.append(0.0)
            
            # z_i + z_j - w_ij <= 1
            row3 = np.zeros(total_vars)
            row3[i] = 1.0
            row3[j] = 1.0
            row3[w_col] = -1.0
            lhs_constraints.append(row3)
            rhs_lb.append(-np.inf)
            rhs_ub.append(1.0)
            
        A = np.array(lhs_constraints)
        constraints = LinearConstraint(A, lb=rhs_lb, ub=rhs_ub)
        
        res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints)
        
        if not res.success:
            print(f"Optimization failed: {res.status}")
            return None
            
        selected_indices = np.where(res.x[:N] > 0.5)[0]
        selected_df = self.candidates.iloc[selected_indices].copy()
        selected_df['player_rating'] = self.ratings[selected_indices]
        
        total_rating = selected_df['player_rating'].sum()
        team_synergy = 0.0
        for i_idx, i in enumerate(selected_indices):
            for j_idx, j in enumerate(selected_indices):
                if i < j:
                    team_synergy += (self.synergy[i, j] + self.synergy[j, i])
                    
        # Sort in realistic batting order: Batters & Keepers first, then Allrounders, then Bowlers
        role_order = {"BATTER": 1, "WICKETKEEPER": 2, "ALLROUNDER": 3, "PACE_BOWLER": 4, "SPIN_BOWLER": 5}
        selected_df['order_rank'] = selected_df['tactical_role'].map(role_order)
        selected_df = selected_df.sort_values(by=["order_rank", "player_rating"], ascending=[True, False]).reset_index(drop=True)
        selected_df.drop(columns=['order_rank'], inplace=True)
        
        return {
            "selected_xi": selected_df,
            "total_team_rating": total_rating,
            "total_team_synergy": team_synergy,
            "composite_team_score": total_rating + team_synergy,
            "format": format_name
        }
