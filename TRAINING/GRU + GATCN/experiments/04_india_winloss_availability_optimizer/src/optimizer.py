import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds

class PlayingXIOptimizer:
    """
    Post-training Human-Constrained Team Selection Engine (MILP).
    Strictly separate from neural training: takes model predictions/ratings,
    optional pairwise synergy S_ij, and human-configured BCCI selection rules
    to pick either an 11-player Playing XI or a 15-player Touring Squad.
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

    @staticmethod
    def standard_bcci_rules(format_name: str = "ODI", target_size: int = 11):
        """Standard BCCI tactical balance defaults for 11-player XI or 15-player Squad."""
        if target_size == 15:
            if format_name == "Test":
                return dict(k_pace=5, k_spin=3, min_keepers=2, min_specialist_bowlers=5, min_bowlers=7, min_batters=8)
            return dict(k_pace=4, k_spin=3, min_keepers=2, min_specialist_bowlers=4, min_bowlers=7, min_batters=8)
        # Standard Playing XI (11)
        if format_name == "Test":
            return dict(k_pace=4, k_spin=1, min_keepers=1, min_specialist_bowlers=3, min_bowlers=5, min_batters=6)
        return dict(k_pace=3, k_spin=2, min_keepers=1, min_specialist_bowlers=3, min_bowlers=5, min_batters=6)

    def solve(
        self,
        format_name: str = "ODI",
        target_size: int = 11,
        k_pace: int = None,
        k_spin: int = None,
        min_keepers: int = None,
        min_specialist_bowlers: int = None,
        min_bowlers: int = None,
        min_batters: int = None,
    ):
        N = self.N
        if N < target_size:
            return None

        defaults = self.standard_bcci_rules(format_name, target_size)
        k_pace = defaults["k_pace"] if k_pace is None else k_pace
        k_spin = defaults["k_spin"] if k_spin is None else k_spin
        min_keepers = defaults["min_keepers"] if min_keepers is None else min_keepers
        min_specialist_bowlers = defaults["min_specialist_bowlers"] if min_specialist_bowlers is None else min_specialist_bowlers
        min_bowlers = defaults["min_bowlers"] if min_bowlers is None else min_bowlers
        min_batters = defaults["min_batters"] if min_batters is None else min_batters

        is_wk = (self.candidates['tactical_role'] == 'WICKETKEEPER').values.astype(float)
        is_specialist_bowler = (self.candidates['tactical_role'].isin(['PACE_BOWLER', 'SPIN_BOWLER'])).values.astype(float)
        is_bowling_option = (self.candidates['tactical_role'].isin(['PACE_BOWLER', 'SPIN_BOWLER', 'ALLROUNDER'])).values.astype(float)
        is_pace = (self.candidates['bowling_class'] == 'PACE').values.astype(float)
        is_spin = (self.candidates['bowling_class'] == 'SPIN').values.astype(float)
        is_batter = (self.candidates['tactical_role'].isin(['BATTER', 'ALLROUNDER', 'WICKETKEEPER'])).values.astype(float)

        # Adaptive feasibility clamping for small touring pools
        min_keepers = min(min_keepers, int(np.sum(is_wk)))
        min_specialist_bowlers = min(min_specialist_bowlers, int(np.sum(is_specialist_bowler)))
        min_bowlers = min(min_bowlers, int(np.sum(is_bowling_option)))
        k_pace = min(k_pace, int(np.sum(is_pace)))
        k_spin = min(k_spin, int(np.sum(is_spin)))
        min_batters = min(min_batters, int(np.sum(is_batter)))

        pairs = [(i, j) for i in range(N) for j in range(i + 1, N)]
        num_pairs = len(pairs)
        total_vars = N + num_pairs

        c = np.zeros(total_vars)
        c[:N] = -self.ratings
        for p_idx, (i, j) in enumerate(pairs):
            c[N + p_idx] = -(self.synergy[i, j] + self.synergy[j, i])

        integrality = np.ones(total_vars)
        bounds = Bounds(lb=np.zeros(total_vars), ub=np.ones(total_vars))

        lhs_constraints, rhs_lb, rhs_ub = [], [], []

        def add_geq(vec, lb_val, ub_val=float(target_size)):
            row = np.zeros(total_vars)
            row[:N] = vec
            lhs_constraints.append(row)
            rhs_lb.append(float(lb_val))
            rhs_ub.append(float(ub_val))

        # 1. Exact team/squad size (11 or 15)
        add_geq(np.ones(N), target_size, target_size)
        if min_keepers > 0: add_geq(is_wk, min_keepers)
        if min_specialist_bowlers > 0: add_geq(is_specialist_bowler, min_specialist_bowlers)
        if min_bowlers > 0: add_geq(is_bowling_option, min_bowlers)
        if k_pace > 0: add_geq(is_pace, k_pace)
        if k_spin > 0: add_geq(is_spin, k_spin)
        if min_batters > 0: add_geq(is_batter, min_batters)

        # McCormick Linearization constraints for w_ij = z_i * z_j
        for p_idx, (i, j) in enumerate(pairs):
            v = N + p_idx
            r_a = np.zeros(total_vars); r_a[v] = 1.0; r_a[i] = -1.0
            lhs_constraints.append(r_a); rhs_lb.append(-np.inf); rhs_ub.append(0.0)
            r_b = np.zeros(total_vars); r_b[v] = 1.0; r_b[j] = -1.0
            lhs_constraints.append(r_b); rhs_lb.append(-np.inf); rhs_ub.append(0.0)
            r_c = np.zeros(total_vars); r_c[i] = 1.0; r_c[j] = 1.0; r_c[v] = -1.0
            lhs_constraints.append(r_c); rhs_lb.append(-np.inf); rhs_ub.append(1.0)

        res = milp(c=c, integrality=integrality, bounds=bounds, constraints=LinearConstraint(np.array(lhs_constraints), rhs_lb, rhs_ub), options={"time_limit": 1.0, "mip_rel_gap": 0.02})

        if not res.success:
            top_idx = np.argsort(-self.ratings)[:target_size]
            selected_df = self.candidates.iloc[top_idx].copy()
            selected_df['predicted_rating'] = self.ratings[top_idx]
            return {"success": False, "selected_xi": selected_df, "objective_value": float(np.sum(self.ratings[top_idx])), "total_synergy": 0.0}

        z_sol = res.x[:N]
        selected_indices = np.where(z_sol > 0.5)[0]
        selected_df = self.candidates.iloc[selected_indices].copy()
        selected_df['predicted_rating'] = self.ratings[selected_indices]

        team_synergy = 0.0
        for i_idx in range(len(selected_indices)):
            for j_idx in range(i_idx + 1, len(selected_indices)):
                oi, oj = selected_indices[i_idx], selected_indices[j_idx]
                team_synergy += (self.synergy[oi, oj] + self.synergy[oj, oi])

        return {
            "success": True,
            "selected_xi": selected_df.sort_values(by="predicted_rating", ascending=False),
            "objective_value": -float(res.fun),
            "total_synergy": float(team_synergy)
        }
