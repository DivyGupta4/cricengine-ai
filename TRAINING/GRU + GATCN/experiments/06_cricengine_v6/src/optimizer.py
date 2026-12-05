import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds


class PlayingXIOptimizer:
    """
    Post-training Human-Constrained Team Selection Engine (MILP).
    Strictly separate from neural training: takes model predictions/ratings,
    optional pairwise synergy S_ij, and explicit disjoint role bounds across:
      - Specialist Batters (tactical_role == 'BATTER')
      - Wicketkeepers (tactical_role == 'WICKETKEEPER')
      - All-Rounders (tactical_role == 'ALLROUNDER')
      - Specialist Bowlers (tactical_role IN ['PACE_BOWLER', 'SPIN_BOWLER'])
    plus tactical Pace / Spin / Bowling-Option / Batting-Option requirements.
    """

    def __init__(
        self,
        candidate_df: pd.DataFrame,
        ratings: np.ndarray,
        synergy_matrix: np.ndarray,
        synergy_weight: float = 0.35,
    ):
        self.candidates = candidate_df.reset_index(drop=True)
        self.ratings = ratings
        self.synergy = synergy_matrix * synergy_weight
        self.N = len(candidate_df)

    @staticmethod
    def standard_bcci_rules(format_name: str = "ODI", target_size: int = 11):
        """Balanced default role bounds for an 11-player Playing XI or 15-player Touring Squad."""
        if target_size == 15:
            # Mirrors standard BCCI 15-man touring template (e.g. 5 BAT, 2 WK, 3 AR, 5 BOWL)
            return dict(
                min_spec_batters=4, max_spec_batters=6,
                min_keepers=2, max_keepers=2,
                min_allrounders=2, max_allrounders=4,
                min_spec_bowlers=4, max_spec_bowlers=6,
                k_pace=4 if format_name == "Test" else 3,
                k_spin=2 if format_name == "Test" else 1,
                min_bowlers=7,
                min_batters=8,
                min_specialist_bowlers=4,
            )
        # Balanced 11-player Playing XI
        if format_name == "Test":
            return dict(
                min_spec_batters=3, max_spec_batters=5,
                min_keepers=1, max_keepers=2,
                min_allrounders=1, max_allrounders=3,
                min_spec_bowlers=3, max_spec_bowlers=5,
                k_pace=3,
                k_spin=1,
                min_bowlers=5,
                min_batters=6,
                min_specialist_bowlers=3,
            )
        return dict(
            min_spec_batters=4, max_spec_batters=5,
            min_keepers=1, max_keepers=2,
            min_allrounders=1, max_allrounders=3,
            min_spec_bowlers=3, max_spec_bowlers=4,
            k_pace=2,
            k_spin=1,
            min_bowlers=5,
            min_batters=6,
            min_specialist_bowlers=3,
        )

    @staticmethod
    def _solve_milp_core(ratings, synergy, target_size, mask_map, linear_constraints_spec):
        n = len(ratings)
        pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
        total_vars = n + len(pairs)

        c = np.zeros(total_vars)
        c[:n] = -ratings
        for p_idx, (i, j) in enumerate(pairs):
            c[n + p_idx] = -(synergy[i, j] + synergy[j, i])

        integrality = np.ones(total_vars)
        bounds = Bounds(lb=np.zeros(total_vars), ub=np.ones(total_vars))

        lhs, lb, ub = [], [], []
        # Exact target_size
        r_sz = np.zeros(total_vars)
        r_sz[:n] = 1.0
        lhs.append(r_sz); lb.append(float(target_size)); ub.append(float(target_size))

        for vec, lo, hi in linear_constraints_spec:
            row = np.zeros(total_vars)
            row[:n] = vec
            lhs.append(row)
            lb.append(float(lo))
            ub.append(float(hi))

        # McCormick Linearization for w_ij = z_i * z_j
        for p_idx, (i, j) in enumerate(pairs):
            v = n + p_idx
            r_a = np.zeros(total_vars); r_a[v] = 1.0; r_a[i] = -1.0
            lhs.append(r_a); lb.append(-np.inf); ub.append(0.0)
            r_b = np.zeros(total_vars); r_b[v] = 1.0; r_b[j] = -1.0
            lhs.append(r_b); lb.append(-np.inf); ub.append(0.0)
            r_c = np.zeros(total_vars); r_c[i] = 1.0; r_c[j] = 1.0; r_c[v] = -1.0
            lhs.append(r_c); lb.append(-np.inf); ub.append(1.0)

        return milp(
            c=c,
            integrality=integrality,
            bounds=bounds,
            constraints=LinearConstraint(np.array(lhs), lb, ub),
            options={"time_limit": 2.0, "mip_rel_gap": 0.01},
        )

    def solve(
        self,
        format_name: str = "ODI",
        target_size: int = 11,
        k_pace: int = None,
        k_spin: int = None,
        min_keepers: int = None,
        max_keepers: int = None,
        min_spec_batters: int = None,
        max_spec_batters: int = None,
        min_allrounders: int = None,
        max_allrounders: int = None,
        min_spec_bowlers: int = None,
        max_spec_bowlers: int = None,
        min_specialist_bowlers: int = None,
        min_bowlers: int = None,
        min_batters: int = None,
        adaptive_clamp: bool = True,
    ):
        N = self.N
        if N < target_size:
            return None

        defaults = self.standard_bcci_rules(format_name, target_size)

        min_sb = defaults["min_spec_batters"] if min_spec_batters is None else min_spec_batters
        max_sb = defaults["max_spec_batters"] if max_spec_batters is None else max_spec_batters
        min_wk = defaults["min_keepers"] if min_keepers is None else min_keepers
        max_wk = defaults["max_keepers"] if max_keepers is None else max_keepers
        min_ar = defaults["min_allrounders"] if min_allrounders is None else min_allrounders
        max_ar = defaults["max_allrounders"] if max_allrounders is None else max_allrounders
        if min_spec_bowlers is not None:
            min_bw = min_spec_bowlers
        elif min_specialist_bowlers is not None:
            min_bw = min_specialist_bowlers
        else:
            min_bw = defaults["min_spec_bowlers"]
        max_bw = defaults["max_spec_bowlers"] if max_spec_bowlers is None else max_spec_bowlers

        k_pace = defaults["k_pace"] if k_pace is None else k_pace
        k_spin = defaults["k_spin"] if k_spin is None else k_spin
        min_bowlers = defaults["min_bowlers"] if min_bowlers is None else min_bowlers
        min_batters = defaults["min_batters"] if min_batters is None else min_batters

        # 4 mutually exclusive primary role vectors
        is_sb = (self.candidates["tactical_role"] == "BATTER").values.astype(float)
        is_wk = (self.candidates["tactical_role"] == "WICKETKEEPER").values.astype(float)
        is_ar = (self.candidates["tactical_role"] == "ALLROUNDER").values.astype(float)
        is_bw = (self.candidates["tactical_role"].isin(["PACE_BOWLER", "SPIN_BOWLER"])).values.astype(float)

        # Tactical capability vectors (overlap across AR + BW or BAT + WK + AR)
        is_bowl_opt = (self.candidates["tactical_role"].isin(["PACE_BOWLER", "SPIN_BOWLER", "ALLROUNDER"])).values.astype(float)
        is_pace = (self.candidates["bowling_class"] == "PACE").values.astype(float)
        is_spin = (self.candidates["bowling_class"] == "SPIN").values.astype(float)
        is_bat_opt = (self.candidates["tactical_role"].isin(["BATTER", "ALLROUNDER", "WICKETKEEPER"])).values.astype(float)

        supply = {
            "sb": int(np.sum(is_sb)),
            "wk": int(np.sum(is_wk)),
            "ar": int(np.sum(is_ar)),
            "bw": int(np.sum(is_bw)),
            "bowl_opt": int(np.sum(is_bowl_opt)),
            "pace": int(np.sum(is_pace)),
            "spin": int(np.sum(is_spin)),
            "bat_opt": int(np.sum(is_bat_opt)),
        }

        if adaptive_clamp:
            min_sb = min(min_sb, supply["sb"])
            min_wk = min(min_wk, supply["wk"])
            min_ar = min(min_ar, supply["ar"])
            min_bw = min(min_bw, supply["bw"])
            k_pace = min(k_pace, supply["pace"])
            k_spin = min(k_spin, supply["spin"])
            min_bowlers = min(min_bowlers, supply["bowl_opt"])
            min_batters = min(min_batters, supply["bat_opt"])

        specs = [
            (is_sb, min_sb, max_sb),
            (is_wk, min_wk, max_wk),
            (is_ar, min_ar, max_ar),
            (is_bw, min_bw, max_bw),
            (is_bowl_opt, min_bowlers, target_size),
            (is_pace, k_pace, target_size),
            (is_spin, k_spin, target_size),
            (is_bat_opt, min_batters, target_size),
        ]

        res = self._solve_milp_core(self.ratings, self.synergy, target_size, supply, specs)

        # Graceful relaxation ONLY when adaptive_clamp=True (for small historical squad pools)
        if not res.success and adaptive_clamp:
            relaxed_specs = [
                (is_wk, min_wk, float(target_size)),
                (is_bw, min_bw, float(target_size)),
                (is_bowl_opt, min_bowlers, float(target_size)),
                (is_pace, k_pace, float(target_size)),
                (is_spin, k_spin, float(target_size)),
                (is_bat_opt, min_batters, float(target_size)),
            ]
            res = self._solve_milp_core(self.ratings, self.synergy, target_size, supply, relaxed_specs)

        if not res.success:
            if not adaptive_clamp:
                return {
                    "success": False,
                    "error": (
                        f"Infeasible role constraints for size {target_size}. "
                        f"Pool supply: Batters={supply['sb']}, WK={supply['wk']}, AR={supply['ar']}, "
                        f"Bowlers={supply['bw']} (Pace={supply['pace']}, Spin={supply['spin']}). "
                        f"Requested bounds: Bat[{min_sb}..{max_sb}], WK[{min_wk}..{max_wk}], "
                        f"AR[{min_ar}..{max_ar}], Bowl[{min_bw}..{max_bw}], Pace>={k_pace}, Spin>={k_spin}, BowlOpts>={min_bowlers}."
                    ),
                    "selected_xi": self.candidates.iloc[0:0].copy(),
                    "objective_value": 0.0,
                    "total_synergy": 0.0,
                    "role_tally": {},
                }
            top_idx = np.argsort(-self.ratings)[:target_size]
            selected_df = self.candidates.iloc[top_idx].copy()
            selected_df["predicted_rating"] = self.ratings[top_idx]
            return {
                "success": False,
                "selected_xi": selected_df,
                "objective_value": float(np.sum(self.ratings[top_idx])),
                "total_synergy": 0.0,
                "role_tally": selected_df["tactical_role"].value_counts().to_dict(),
            }

        z_sol = res.x[:N]
        selected_indices = np.where(z_sol > 0.5)[0]
        selected_df = self.candidates.iloc[selected_indices].copy()
        selected_df["predicted_rating"] = self.ratings[selected_indices]

        team_synergy = 0.0
        for i_idx in range(len(selected_indices)):
            for j_idx in range(i_idx + 1, len(selected_indices)):
                oi, oj = selected_indices[i_idx], selected_indices[j_idx]
                team_synergy += self.synergy[oi, oj] + self.synergy[oj, oi]

        tally = {
            "BATTER": int((selected_df["tactical_role"] == "BATTER").sum()),
            "WICKETKEEPER": int((selected_df["tactical_role"] == "WICKETKEEPER").sum()),
            "ALLROUNDER": int((selected_df["tactical_role"] == "ALLROUNDER").sum()),
            "BOWLER": int(selected_df["tactical_role"].isin(["PACE_BOWLER", "SPIN_BOWLER"]).sum()),
            "PACE": int((selected_df["bowling_class"] == "PACE").sum()),
            "SPIN": int((selected_df["bowling_class"] == "SPIN").sum()),
        }

        return {
            "success": True,
            "selected_xi": selected_df.sort_values(by="predicted_rating", ascending=False),
            "objective_value": -float(res.fun),
            "total_synergy": float(team_synergy),
            "role_tally": tally,
        }
