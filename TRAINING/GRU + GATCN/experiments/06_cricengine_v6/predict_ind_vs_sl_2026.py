import os
import sys
import json

EXP6_DIR = os.path.abspath(os.path.dirname(__file__))
BASE_DIR = os.path.abspath(os.path.join(EXP6_DIR, "..", ".."))
DASH_DIR = os.path.join(BASE_DIR, "dashboard")
sys.path.insert(0, DASH_DIR)

import app as dash_app


def main():
    series_results = []
    for fx in dash_app.UPCOMING_SERIES_FIXTURES:
        payload = {
            "team": fx["team"],
            "opponent": fx["opponent"],
            "format": fx["format"],
            "before_date": fx["before_date"],
            "venue": fx["venue"],
            "home_mode": fx["home_mode"],
            "comp_tier": fx["comp_tier"],
            "sync_ctx": True,
            "workflow_mode": "two_stage",
            "target_size": 11,
            "pool_mode": fx["pool_mode"],
            "pool_exp": "fmt_played",
            "synergy_weight": 0.0,
            "filter_inj": True,
            "strict": True,
            "min_spec_batters": 4,
            "max_spec_batters": 5,
            "min_keepers": 1,
            "max_keepers": 2,
            "min_allrounders": 1,
            "max_allrounders": 3,
            "min_spec_bowlers": 3,
            "max_spec_bowlers": 4,
            "k_pace": 2,
            "k_spin": 1,
            "min_bowlers": 5,
            "opp_squad_pids": fx["opp_squad_pids"],
        }
        res, code = dash_app._execute_future_team_pipeline(payload)
        if code != 200:
            raise RuntimeError(f"Failed fixture {fx['fixture_id']}: {res}")
        res["fixture"] = fx
        series_results.append(res)

    odi1 = series_results[0]
    out = {
        "as_of_date": odi1["fixture"]["before_date"],
        "format": "ODI",
        "data_cutoff": "2026-10-25 (DB historical matches strictly prior to tour start)",
        "opponent_reference": odi1["opponent_context"],
        "opponent_xi": [p["canonical_name"] for p in odi1["opponent_predictions"]],
        "own_15_squad": odi1["stage_a_own_squad"],
        "official_playing_xi": odi1["stage_b_playing_xi"],
        "upcoming_series": series_results,
    }
    out_path = os.path.join(EXP6_DIR, "results", "ind_vs_sl_2026_odi_prediction.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    dash_app.con.close()

    for res in series_results:
        fx = res["fixture"]
        stA = res["stage_a_own_squad"]
        stB = res["stage_b_playing_xi"]
        print("=" * 84)
        print(f"FIXTURE: {fx['title']} | {fx['date_label']} | {fx['venue']} (HOME)")
        print(f"OPPONENT: {res['opponent_context']} -> {[p['canonical_name'] for p in res['opponent_predictions']]}")
        print(f"SL Bench (4): {[p['canonical_name'] for p in res.get('opp_bench', [])]}")
        print(f"\n  [Stage A] Own 15-Squad {stA['role_tally']} | BCCI Overlap: {stA['official_squad_overlap']}/15")
        for i, p in enumerate(stA["selected"], 1):
            tag = "[BCCI 15]" if p["in_official_squad"] else "[MODEL]"
            print(f"    {i:2d}. {p['canonical_name']:20s} | {p['tactical_role']:12s} ({p['bowling_class']:4s}) | Runs={p['pred_runs']:5.1f} (±{p['runs_std']:.2f}) | Wkts={p['pred_wkts']:4.2f} | Score={p['model_rating']:4.1f} {tag}")
        print(f"\n  [Stage B] Official Playing XI {stB['role_tally']}")
        for i, p in enumerate(stB["selected"], 1):
            h2h = p["top_h2h_attn"][0] if p.get("top_h2h_attn") else {}
            h2h_str = f"{h2h.get('source_name')} ({h2h.get('attention')}, {h2h.get('h2h_balls',0)}b/{h2h.get('h2h_runs',0)}r/{h2h.get('h2h_wkts',0)}w)" if h2h else "-"
            print(f"    {i:2d}. {p['canonical_name']:20s} | {p['tactical_role']:12s} ({p['bowling_class']:4s}) | Runs={p['pred_runs']:5.1f} [{p['pi90_low']:.1f}-{p['pi90_high']:.1f}] | Wkts={p['pred_wkts']:4.2f} | Score={p['model_rating']:4.1f} | TopH2H={h2h_str}")
        print(f"  India Bench (4): {[(p['canonical_name'], p['tactical_role'], p['pred_runs'], p['pred_wkts'], p['model_rating']) for p in stB['bench']]}")
        opp_top = sorted(res["opponent_predictions"], key=lambda x: -x["pred_runs"])[:4]
        print(f"  SL Projected Top Threats: {[(p['canonical_name'], p['pred_runs'], p['pred_wkts']) for p in opp_top]}")


if __name__ == "__main__":
    main()
