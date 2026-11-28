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
        3. sum_{i in Specialist Bowlers} z_i >= 3       (Frontline attack)
        4. sum_{i in Bowlers+Allrounders} z_i >= 5      (At least 5 bowling options)
        5. sum_{i in Pace} z_i >= k_pace                (Pace allocation)
        6. sum_{i in Spin} z_i >= k_spin                (Spin allocation)
        7. sum_{i in Batters+Keepers+AR} z_i >= 6       (Batting depth)
        8. McCormick linearization constraints for w_ij:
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
        if N < 11:
            return None
            
        # Indicator vectors
        is_wk = (self.candidates['tactical_role'] == 'WICKETKEEPER').values.astype(float)
        is_specialist_bowler = (self.candidates['tactical_role'].isin(['PACE_BOWLER', 'SPIN_BOWLER'])).values.astype(float)
        is_bowling_option = (self.candidates['tactical_role'].isin(['PACE_BOWLER', 'SPIN_BOWLER', 'ALLROUNDER'])).values.astype(float)
        is_pace = (self.candidates['bowling_class'] == 'PACE').values.astype(float)
        is_spin = (self.candidates['bowling_class'] == 'SPIN').values.astype(float)
        is_batter = (self.candidates['tactical_role'].isin(['BATTER', 'ALLROUNDER', 'WICKETKEEPER'])).values.astype(float)
        
        # Adaptive feasibility bounds for squads
        avail_wk = int(np.sum(is_wk))
        min_keepers = min(min_keepers, avail_wk) if avail_wk > 0 else 0
        
        avail_spec_bowl = int(np.sum(is_specialist_bowler))
        min_specialist_bowlers = min(min_specialist_bowlers, avail_spec_bowl)
        
        avail_bowl_opt = int(np.sum(is_bowling_option))
        min_bowlers = min(min_bowlers, avail_bowl_opt)
        
        avail_pace = int(np.sum(is_pace))
        k_pace = min(k_pace, avail_pace)
        
        avail_spin = int(np.sum(is_spin))
        k_spin = min(k_spin, avail_spin)
        
        # Pairs (i, j) for synergy linearization: N*(N-1)//2 pairs
        pairs = []
        for i in range(N):
            for j in range(i + 1, N):
                pairs.append((i, j))
        num_pairs = len(pairs)
        total_vars = N + num_pairs
        
        # Objective Vector (minimize negative objective)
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
        if min_keepers > 0:
            row = np.zeros(total_vars)
            row[:N] = is_wk
            lhs_constraints.append(row)
            rhs_lb.append(float(min_keepers))
            rhs_ub.append(11.0)
        
        # 3. Specialist Bowlers >= min_specialist_bowlers
        if min_specialist_bowlers > 0:
            row = np.zeros(total_vars)
            row[:N] = is_specialist_bowler
            lhs_constraints.append(row)
            rhs_lb.append(float(min_specialist_bowlers))
            rhs_ub.append(11.0)
        
        # 4. Total Bowling Options >= min_bowlers
        if min_bowlers > 0:
            row = np.zeros(total_vars)
            row[:N] = is_bowling_option
            lhs_constraints.append(row)
            rhs_lb.append(float(min_bowlers))
            rhs_ub.append(11.0)
        
        # 5. Pace allocation >= k_pace
        if k_pace > 0:
            row = np.zeros(total_vars)
            row[:N] = is_pace
            lhs_constraints.append(row)
            rhs_lb.append(float(k_pace))
            rhs_ub.append(11.0)
        
        # 6. Spin allocation >= k_spin
        if k_spin > 0:
            row = np.zeros(total_vars)
            row[:N] = is_spin
            lhs_constraints.append(row)
            rhs_lb.append(float(k_spin))
            rhs_ub.append(11.0)
        
        # 7. Batting depth >= 6
        avail_bat = int(np.sum(is_batter))
        min_bat = min(6, avail_bat)
        if min_bat > 0:
            row = np.zeros(total_vars)
            row[:N] = is_batter
            lhs_constraints.append(row)
            rhs_lb.append(float(min_bat))
            rhs_ub.append(11.0)
        
        # McCormick Linearization:
        # For each pair (i, j) with index p:
        # a) w_ij <= z_i  ==>  w_ij - z_i <= 0
        # b) w_ij <= z_j  ==>  w_ij - z_j <= 0
        # c) w_ij >= z_i + z_j - 1 ==>  z_i + z_j - w_ij <= 1
        for p_idx, (i, j) in enumerate(pairs):
            var_idx = N + p_idx
            
            # w_ij - z_i <= 0
            row_a = np.zeros(total_vars)
            row_a[var_idx] = 1.0
            row_a[i] = -1.0
            lhs_constraints.append(row_a)
            rhs_lb.append(-np.inf)
            rhs_ub.append(0.0)
            
            # w_ij - z_j <= 0
            row_b = np.zeros(total_vars)
            row_b[var_idx] = 1.0
            row_b[j] = -1.0
            lhs_constraints.append(row_b)
            rhs_lb.append(-np.inf)
            rhs_ub.append(0.0)
            
            # z_i + z_j - w_ij <= 1
            row_c = np.zeros(total_vars)
            row_c[i] = 1.0
            row_c[j] = 1.0
            row_c[var_idx] = -1.0
            lhs_constraints.append(row_c)
            rhs_lb.append(-np.inf)
            rhs_ub.append(1.0)
            
        A = np.array(lhs_constraints)
        constraints = LinearConstraint(A, rhs_lb, rhs_ub)
        
        res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints, options={"time_limit": 1.0, "mip_rel_gap": 0.02})
        
        if not res.success:
            # Fallback to top 11 by rating
            top_11_idx = np.argsort(-self.ratings)[:11]
            selected_df = self.candidates.iloc[top_11_idx].copy()
            selected_df['predicted_rating'] = self.ratings[top_11_idx]
            return {
                "success": False,
                "selected_xi": selected_df,
                "objective_value": float(np.sum(self.ratings[top_11_idx])),
                "total_synergy": 0.0
            }
            
        z_sol = res.x[:N]
        selected_indices = np.where(z_sol > 0.5)[0]
        selected_df = self.candidates.iloc[selected_indices].copy()
        selected_df['predicted_rating'] = self.ratings[selected_indices]
        
        # Calculate selected team synergy
        team_synergy = 0.0
        for i_idx in range(len(selected_indices)):
            for j_idx in range(i_idx + 1, len(selected_indices)):
                orig_i = selected_indices[i_idx]
                orig_j = selected_indices[j_idx]
                team_synergy += (self.synergy[orig_i, orig_j] + self.synergy[orig_j, orig_i])
                
        return {
            "success": True,
            "selected_xi": selected_df.sort_values(by="predicted_rating", ascending=False),
            "objective_value": -float(res.fun),
            "total_synergy": float(team_synergy)
        }
