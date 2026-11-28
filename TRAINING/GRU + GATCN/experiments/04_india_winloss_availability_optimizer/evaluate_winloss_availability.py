import os
import sys
import json
import torch
import numpy as np
import pandas as pd
from scipy.stats import ttest_ind, mannwhitneyu
import duckdb
import matplotlib.pyplot as plt
from tqdm import tqdm

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.model import MultiFormat_GRU_GATCN
from src.india_pool import IndiaPlayerPool
from src.optimizer import PlayingXIOptimizer

def run_evaluation():
    device = torch.device(Config.DEVICE)
    print("=" * 75)
    print("  CRICENGINE AI — EXPERIMENT 4: INDIA WIN/LOSS & AVAILABILITY BENCHMARK")
    print("=" * 75)
    print(f"Device:           {device}")
    print(f"Checkpoint:       {Config.EXP3_CHECKPOINT}")
    print(f"Results Dir:      {Config.RESULTS_DIR}")
    print("=" * 75 + "\n")
    
    if not os.path.exists(Config.EXP3_CHECKPOINT):
        print(f"ERROR: Checkpoint not found at {Config.EXP3_CHECKPOINT}")
        return
        
    checkpoint = torch.load(Config.EXP3_CHECKPOINT, map_location=device, weights_only=False)
    scaler_mean = checkpoint["scaler_stats"]["mean"]
    scaler_std = checkpoint["scaler_stats"]["std"]
    print(f"Loaded optimal checkpoint trained to Epoch {checkpoint['epoch']} (Best Val Loss: {checkpoint['best_val_loss']:.4f})")
    
    model = MultiFormat_GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        format_emb_dim=16,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS
    ).to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    
    # 1. Load Player Pool
    pool = IndiaPlayerPool()
    all_india_eligible = pool.get_all_india_eligible(min_career_matches=5)
    active_india_all = pool.get_active_india_pool(active_india_since="2021-01-01", min_india_matches=1)
    
    # Top 36 Active India National Contenders across tactical roles
    role_quotas = {"BATTER": 10, "WICKETKEEPER": 4, "ALLROUNDER": 7, "PACE_BOWLER": 9, "SPIN_BOWLER": 6}
    top_candidates = []
    for role, quota in role_quotas.items():
        role_subset = active_india_all[active_india_all['tactical_role'] == role].head(quota)
        top_candidates.append(role_subset)
    cand_active_pool = pd.concat(top_candidates).drop_duplicates(subset=['player_id']).reset_index(drop=True)
    print(f"Active India National Pool (2021-2026 caps): {len(active_india_all)} total | Top Contenders Subset: {len(cand_active_pool)}")

    # 2. Load chronological player sequences strictly using training scaler_stats
    con = duckdb.connect()
    con.execute(f"ATTACH '{Config.CANONICAL_DB_PATH}' AS cric (READ_ONLY);")
    
    relevant_pids = set(cand_active_pool['player_id']).union(set(all_india_eligible[all_india_eligible['india_matches'] >= 1]['player_id']))
    pid_list_str = ", ".join([f"'{pid}'" for pid in relevant_pids])
    
    hist_query = f"""
        SELECT 
            player_id,
            match_id,
            start_date,
            {", ".join(Config.FEATURE_COLS)}
        FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
        WHERE in_starting_xi = TRUE
          AND player_id IN ({pid_list_str})
        ORDER BY start_date ASC, match_id ASC
    """
    print("Loading chronological match histories for Indian players & standardizing with checkpoint scaler_stats...")
    hist_df = con.execute(hist_query).df()
    for col in Config.FEATURE_COLS:
        hist_df[col] = pd.to_numeric(hist_df[col], errors='coerce').fillna(0.0).astype(np.float32)
    norm_vals = (hist_df[Config.FEATURE_COLS].values - scaler_mean) / scaler_std
    hist_df[Config.FEATURE_COLS] = norm_vals.astype(np.float32)
    hist_df['start_date_str'] = hist_df['start_date'].astype(str).str[:10]
    
    # Index history per player as (dates_list, feature_matrix)
    player_hist_lookup = {}
    for pid, grp in hist_df.groupby('player_id', sort=False):
        player_hist_lookup[pid] = (
            grp['start_date_str'].values,
            grp[Config.FEATURE_COLS].values
        )

    # 3. Ingest India Test Fixtures (2024-2026) with Match Outcomes and Squads
    query = f"""
        WITH match_starting_xi AS (
            SELECT 
                match_id,
                match_format,
                start_date,
                opposition_team,
                venue_name,
                list(player_id) as actual_xi_ids
            FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
            WHERE team_name = 'India' 
              AND strftime(try_cast(start_date as date), '%Y') >= '2024'
              AND in_starting_xi = TRUE
            GROUP BY match_id, match_format, start_date, opposition_team, venue_name
            HAVING COUNT(DISTINCT player_id) = 11
        ),
        series_squads AS (
            SELECT 
                m1.match_id,
                list(DISTINCT p2.player_id) as series_squad_ids
            FROM match_starting_xi m1
            JOIN cric.dim_match m2 ON m1.match_format = m2.match_format 
                AND abs(date_diff('day', try_cast(m1.start_date as date), try_cast(m2.start_date as date))) <= 35
            JOIN cric.fact_match_participation p2 ON m2.match_id = p2.match_id AND p2.team_name = 'India'
            GROUP BY m1.match_id
        )
        SELECT 
            m.match_id,
            m.match_format,
            m.start_date,
            m.opposition_team,
            m.venue_name,
            c.outcome_winner,
            c.outcome_result,
            CASE 
                WHEN c.outcome_winner = 'India' THEN 'WIN'
                WHEN c.outcome_winner IS NOT NULL AND c.outcome_winner != 'India' AND c.outcome_result IS NULL THEN 'LOSS'
                ELSE 'OTHER'
            END as outcome_cat,
            m.actual_xi_ids,
            s.series_squad_ids
        FROM match_starting_xi m
        LEFT JOIN cric.dim_match_context c ON m.match_id = c.match_id
        LEFT JOIN series_squads s ON m.match_id = s.match_id
        ORDER BY m.start_date ASC;
    """
    matches_df = con.execute(query).df()
    con.close()
    
    print(f"Loaded {len(matches_df)} historical India test fixtures (2024-2026).")
    print(f"Outcome breakdown: {matches_df['outcome_cat'].value_counts().to_dict()}\n")
    
    def build_point_in_time_tensors(cand_df, match_date_str):
        N = len(cand_df)
        seqs = np.zeros((N, Config.SEQUENCE_LENGTH, Config.INPUT_DIM), dtype=np.float32)
        for i, row in cand_df.iterrows():
            pid = row['player_id']
            if pid in player_hist_lookup:
                dates, feats = player_hist_lookup[pid]
                # Strictly historical matches BEFORE match_date_str
                idx = np.searchsorted(dates, match_date_str, side='left')
                if idx > 0:
                    hist_slice = feats[max(0, idx - Config.SEQUENCE_LENGTH):idx]
                    if len(hist_slice) < Config.SEQUENCE_LENGTH:
                        seqs[i, Config.SEQUENCE_LENGTH - len(hist_slice):] = hist_slice
                    else:
                        seqs[i] = hist_slice
        x_seq = torch.tensor(seqs, device=device)
        src = np.repeat(np.arange(N), N)
        dst = np.tile(np.arange(N), N)
        edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long, device=device)
        lhb_mask = torch.tensor(cand_df['is_lhb'].values, device=device)
        b_class_map = {"PACE": 1, "SPIN": 2, "NONE": 0}
        b_classes = [b_class_map.get(c, 0) for c in cand_df['bowling_class'].values]
        return x_seq, edge_index, lhb_mask, b_classes

    def solve_for_pool(cand_df, fmt, match_date_str, target_size=11):
        if len(cand_df) < target_size:
            return set(), []
        f_idx = Config.FORMAT_MAP.get(fmt, 2)
        
        x_seq, edge_idx, lhb_mask, b_classes = build_point_in_time_tensors(cand_df, match_date_str)
        _, pred_runs_z, pred_wkts_z, emb = model(x_seq, torch.tensor(f_idx, device=device), edge_idx)
        S = model.extract_synergy_matrix(emb, lhb_mask, b_classes).detach().cpu().numpy()
        
        # Compute match-value score from the TRAINED batting & bowling heads (unstandardized):
        # 1 wicket = 20 runs match equity (consistent with 10x wicket loss multiplier)
        pred_runs_raw = pred_runs_z.detach().cpu().numpy() * scaler_std[0] + scaler_mean[0]
        pred_wkts_raw = pred_wkts_z.detach().cpu().numpy() * scaler_std[7] + scaler_mean[7]
        raw_value = pred_runs_raw + 20.0 * pred_wkts_raw
        ratings = 50.0 + (raw_value - raw_value.min()) / (raw_value.max() - raw_value.min() + 1e-6) * 45.0
        
        opt = PlayingXIOptimizer(cand_df, ratings, S, synergy_weight=Config.SYNERGY_WEIGHT)
        res = opt.solve(format_name=fmt, target_size=target_size)
        if not res:
            return set(), []
        return set(res["selected_xi"]["player_id"].values), list(res["selected_xi"]["canonical_name"].values)

    records = []
    print("Evaluating point-in-time selection agreement across all 130 fixtures...")
    print("  • Setting A & C: Predict 15-player Touring Squad (compare vs Series Squad & XI Coverage)")
    print("  • Setting B:     Predict 11-player Playing XI from Touring Squad (finalized for Win/Loss)\n")
    with torch.no_grad():
        for _, row in tqdm(matches_df.iterrows(), total=len(matches_df), desc="Benchmarking Matches"):
            m_id = row['match_id']
            fmt = row['match_format']
            s_date = str(row['start_date'])[:10]
            opp = row['opposition_team']
            venue = row['venue_name']
            outcome = row['outcome_cat']
            actual_xi_ids = set(row['actual_xi_ids'])
            squad_ids = set(row['series_squad_ids']) if row['series_squad_ids'] is not None else set()
            squad_ids = squad_ids.union(actual_xi_ids)
            denom_squad = float(min(15, max(len(squad_ids), 11)))
            
            # Setting A: Active National Pool -> Predict 15-player Squad
            pred_a_ids, names_a = solve_for_pool(cand_active_pool, fmt, s_date, target_size=15)
            overlap_a_xi = len(pred_a_ids.intersection(actual_xi_ids))
            overlap_a_sq = len(pred_a_ids.intersection(squad_ids))
            agree_pct_a = (overlap_a_sq / denom_squad) * 100.0
            xi_cov_a = (overlap_a_xi / 11.0) * 100.0
            
            # Setting C: Injury & Retirement Filtered Pool -> Predict 15-player Squad
            cand_inj = cand_active_pool[cand_active_pool.apply(
                lambda r: pool.is_player_available(r['canonical_name'], s_date, fmt), axis=1
            )].copy().reset_index(drop=True)
            pred_c_ids, names_c = solve_for_pool(cand_inj, fmt, s_date, target_size=15)
            overlap_c_xi = len(pred_c_ids.intersection(actual_xi_ids))
            overlap_c_sq = len(pred_c_ids.intersection(squad_ids))
            agree_pct_c = (overlap_c_sq / denom_squad) * 100.0
            xi_cov_c = (overlap_c_xi / 11.0) * 100.0
            
            # Setting B: Squad-Constrained -> Predict 11-player Playing XI
            cand_squad = all_india_eligible[all_india_eligible['player_id'].isin(squad_ids)].copy().reset_index(drop=True)
            pred_b_ids, names_b = solve_for_pool(cand_squad, fmt, s_date, target_size=11)
            overlap_b = len(pred_b_ids.intersection(actual_xi_ids))
            agree_pct_b = (overlap_b / 11.0) * 100.0
            squad_size = len(cand_squad)
            
            actual_names = list(all_india_eligible[all_india_eligible['player_id'].isin(actual_xi_ids)]['canonical_name'].values)
            records.append({
                "match_id": m_id,
                "format": fmt,
                "start_date": s_date,
                "opposition": opp,
                "venue": venue,
                "outcome": outcome,
                "squad_size": squad_size,
                "unconstrained_overlap": overlap_a_sq,
                "unconstrained_xi_coverage_cnt": overlap_a_xi,
                "unconstrained_xi_coverage_pct": xi_cov_a,
                "unconstrained_agreement_pct": agree_pct_a,
                "injury_filtered_overlap": overlap_c_sq,
                "injury_filtered_xi_coverage_cnt": overlap_c_xi,
                "injury_filtered_xi_coverage_pct": xi_cov_c,
                "injury_filtered_agreement_pct": agree_pct_c,
                "squad_constrained_overlap": overlap_b,
                "squad_constrained_agreement_pct": agree_pct_b,
                "actual_xi_names": actual_names,
                "unconstrained_selected_xi": names_a,
                "injury_filtered_selected_xi": names_c,
                "squad_selected_xi_names": names_b
            })
            
    res_df = pd.DataFrame(records)
    
    # -------------------------------------------------------------
    # 4. Statistical Analysis & Win vs Loss Stratification
    # -------------------------------------------------------------
    print("\n" + "=" * 75)
    print("  EXPERIMENT 4: KEY FINDINGS & STRATIFIED METRICS")
    print("=" * 75)
    
    print(f"\n[OVERALL SELECTION AGREEMENT (130 Matches)]")
    print(f"1. Setting A (15-Man Squad from Active Pool):   {res_df['unconstrained_agreement_pct'].mean():.2f}% +/- {res_df['unconstrained_agreement_pct'].std(ddof=1):.2f}% vs Series Squad | XI Coverage: {res_df['unconstrained_xi_coverage_pct'].mean():.2f}% ({res_df['unconstrained_xi_coverage_cnt'].mean():.1f}/11)")
    print(f"2. Setting C (15-Man Squad, Injury-Filtered):   {res_df['injury_filtered_agreement_pct'].mean():.2f}% +/- {res_df['injury_filtered_agreement_pct'].std(ddof=1):.2f}% vs Series Squad | XI Coverage: {res_df['injury_filtered_xi_coverage_pct'].mean():.2f}% ({res_df['injury_filtered_xi_coverage_cnt'].mean():.1f}/11)")
    print(f"3. Setting B (11-Man XI from Touring Squad):    {res_df['squad_constrained_agreement_pct'].mean():.2f}% +/- {res_df['squad_constrained_agreement_pct'].std(ddof=1):.2f}% ({res_df['squad_constrained_overlap'].mean():.1f} +/- {res_df['squad_constrained_overlap'].std(ddof=1):.1f} / 11)")
    
    wins_df = res_df[res_df['outcome'] == 'WIN']
    loss_df = res_df[res_df['outcome'] == 'LOSS']
    
    win_mean_b = wins_df['squad_constrained_agreement_pct'].mean()
    win_std_b = wins_df['squad_constrained_agreement_pct'].std(ddof=1)
    loss_mean_b = loss_df['squad_constrained_agreement_pct'].mean()
    loss_std_b = loss_df['squad_constrained_agreement_pct'].std(ddof=1)
    
    t_stat_b, p_val_b = ttest_ind(wins_df['squad_constrained_agreement_pct'], loss_df['squad_constrained_agreement_pct'], equal_var=False)
    u_stat_b, mwu_p_b = mannwhitneyu(wins_df['squad_constrained_agreement_pct'], loss_df['squad_constrained_agreement_pct'])
    
    print(f"\n[WIN VS LOSS STRATIFICATION (Setting B: Squad-Constrained)]")
    print(f"  • Indian Wins (N = {len(wins_df)}):   {win_mean_b:.2f}% +/- {win_std_b:.2f}% ({wins_df['squad_constrained_overlap'].mean():.1f} / 11)")
    print(f"  • Indian Losses (N = {len(loss_df)}): {loss_mean_b:.2f}% +/- {loss_std_b:.2f}% ({loss_df['squad_constrained_overlap'].mean():.1f} / 11)")
    print(f"  • Difference (Wins - Losses):     {win_mean_b - loss_mean_b:+.2f}%")
    print(f"  • Welch's t-test:                 t = {t_stat_b:.3f}, p-value = {p_val_b:.4e}")
    print(f"  • Mann-Whitney U test:            U = {u_stat_b:.1f}, p-value = {mwu_p_b:.4e}")
    
    print(f"\n[BREAKDOWN BY CRICKET FORMAT (ALL 3 SETTINGS, MEAN +/- STD)]")
    format_summary = {}
    for fmt in ["Test", "ODI", "T20"]:
        fmt_all = res_df[res_df['format'] == fmt]
        fmt_wins = fmt_all[fmt_all['outcome'] == 'WIN']
        fmt_loss = fmt_all[fmt_all['outcome'] == 'LOSS']
        
        all_m = fmt_all['squad_constrained_agreement_pct'].mean()
        all_s = fmt_all['squad_constrained_agreement_pct'].std(ddof=1)
        w_m = fmt_wins['squad_constrained_agreement_pct'].mean() if len(fmt_wins) > 0 else 0.0
        w_s = fmt_wins['squad_constrained_agreement_pct'].std(ddof=1) if len(fmt_wins) > 1 else 0.0
        l_m = fmt_loss['squad_constrained_agreement_pct'].mean() if len(fmt_loss) > 0 else 0.0
        l_s = fmt_loss['squad_constrained_agreement_pct'].std(ddof=1) if len(fmt_loss) > 1 else 0.0
        a_m, a_s = fmt_all['unconstrained_agreement_pct'].mean(), fmt_all['unconstrained_agreement_pct'].std(ddof=1)
        c_m, c_s = fmt_all['injury_filtered_agreement_pct'].mean(), fmt_all['injury_filtered_agreement_pct'].std(ddof=1)
        
        format_summary[fmt] = {
            "total_matches": len(fmt_all),
            "wins_count": len(fmt_wins),
            "loss_count": len(fmt_loss),
            "overall_agreement_pct": float(all_m),
            "overall_std_pct": float(all_s),
            "wins_agreement_pct": float(w_m),
            "wins_std_pct": float(w_s),
            "loss_agreement_pct": float(l_m),
            "loss_std_pct": float(l_s),
            "delta_pct": float(w_m - l_m),
            "unconstrained_pct": float(a_m),
            "unconstrained_std_pct": float(a_s),
            "injury_filtered_pct": float(c_m),
            "injury_filtered_std_pct": float(c_s)
        }
        print(f"  • {fmt:5s} | A: {a_m:.1f}+/-{a_s:.1f}% | C: {c_m:.1f}+/-{c_s:.1f}% | B: {all_m:.1f}+/-{all_s:.1f}% | B-Wins ({len(fmt_wins)}): {w_m:.1f}+/-{w_s:.1f}% | B-Losses ({len(fmt_loss)}): {l_m:.1f}+/-{l_s:.1f}%")

    # -------------------------------------------------------------
    # 5. Generate Visual Figures
    # -------------------------------------------------------------
    os.makedirs(Config.RESULTS_DIR, exist_ok=True)
    
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=300)
    formats = ["Test", "ODI", "T20", "Overall"]
    w_vals = [format_summary["Test"]["wins_agreement_pct"], format_summary["ODI"]["wins_agreement_pct"], format_summary["T20"]["wins_agreement_pct"], win_mean_b]
    l_vals = [format_summary["Test"]["loss_agreement_pct"], format_summary["ODI"]["loss_agreement_pct"], format_summary["T20"]["loss_agreement_pct"], loss_mean_b]
    x = np.arange(len(formats))
    width = 0.35
    rects1 = ax.bar(x - width/2, w_vals, width, label='India Wins (Well-Played)', color='#1f77b4', edgecolor='black', linewidth=1.2)
    rects2 = ax.bar(x + width/2, l_vals, width, label='India Losses (Not Up to Mark)', color='#d62728', edgecolor='black', linewidth=1.2)
    ax.set_ylabel('Selection Agreement with Actual Playing XI (%)', fontsize=12, fontweight='bold')
    ax.set_title('Model Selection Agreement in India Wins vs Losses\n(Squad-Constrained Point-in-Time Optimizer, 130 Matches 2024-2026)', fontsize=11.5, fontweight='bold', pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(formats, fontsize=11, fontweight='bold')
    ax.set_ylim(0, 100)
    ax.grid(axis='y', linestyle='--', alpha=0.5)
    ax.legend(fontsize=10.5, loc='upper right')
    for rect in list(rects1) + list(rects2):
        h = rect.get_height()
        ax.annotate(f'{h:.1f}%', xy=(rect.get_x() + rect.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=10, fontweight='bold')
    fig.tight_layout()
    fig1_path = os.path.join(Config.RESULTS_DIR, "fig1_win_vs_loss_agreement.png")
    fig.savefig(fig1_path)
    plt.close()
    
    fig, ax = plt.subplots(figsize=(8.5, 5), dpi=300)
    regimes = ["Setting A:\n15-Player Squad\n(Active National Pool)", "Setting C:\n15-Player Squad\n(Injury Filtered)", "Setting B:\n11-Player XI\n(From Tour Squad)"]
    regime_vals = [res_df['unconstrained_agreement_pct'].mean(), res_df['injury_filtered_agreement_pct'].mean(), res_df['squad_constrained_agreement_pct'].mean()]
    bars = ax.bar(regimes, regime_vals, color=['#aec7e8', '#ff7f0e', '#2ca02c'], edgecolor='black', width=0.55, linewidth=1.2)
    ax.set_ylabel('Mean Selection Agreement (%)', fontsize=12, fontweight='bold')
    ax.set_title('Stage 1 (15-Man Squad Selection) vs Stage 2 (11-Man Playing XI Selection)', fontsize=11.5, fontweight='bold', pad=12)
    ax.set_ylim(0, 100)
    ax.grid(axis='y', linestyle='--', alpha=0.5)
    bar_notes = [f"{regime_vals[0]:.1f}%\n(XI Cov: {res_df['unconstrained_xi_coverage_cnt'].mean():.1f}/11)", f"{regime_vals[1]:.1f}%\n(XI Cov: {res_df['injury_filtered_xi_coverage_cnt'].mean():.1f}/11)", f"{regime_vals[2]:.1f}%\n({res_df['squad_constrained_overlap'].mean():.1f}/11)"]
    for bar, note in zip(bars, bar_notes):
        h = bar.get_height()
        ax.annotate(note, xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 4), textcoords="offset points", ha='center', va='bottom', fontsize=10, fontweight='bold')
    fig.tight_layout()
    fig2_path = os.path.join(Config.RESULTS_DIR, "fig2_availability_regime_jump.png")
    fig.savefig(fig2_path)
    plt.close()
    
    out_json = {
        "overall_summary": {
            "total_matches_evaluated": len(res_df),
            "active_pool_size": len(cand_active_pool),
            "unconstrained_mean_agreement": float(res_df['unconstrained_agreement_pct'].mean()),
            "unconstrained_std_agreement": float(res_df['unconstrained_agreement_pct'].std(ddof=1)),
            "unconstrained_xi_coverage_pct": float(res_df['unconstrained_xi_coverage_pct'].mean()),
            "unconstrained_xi_coverage_std": float(res_df['unconstrained_xi_coverage_pct'].std(ddof=1)),
            "injury_filtered_mean_agreement": float(res_df['injury_filtered_agreement_pct'].mean()),
            "injury_filtered_std_agreement": float(res_df['injury_filtered_agreement_pct'].std(ddof=1)),
            "injury_filtered_xi_coverage_pct": float(res_df['injury_filtered_xi_coverage_pct'].mean()),
            "injury_filtered_xi_coverage_std": float(res_df['injury_filtered_xi_coverage_pct'].std(ddof=1)),
            "squad_constrained_mean_agreement": float(res_df['squad_constrained_agreement_pct'].mean()),
            "squad_constrained_std_agreement": float(res_df['squad_constrained_agreement_pct'].std(ddof=1))
        },
        "win_vs_loss_analysis": {
            "wins_count": len(wins_df),
            "losses_count": len(loss_df),
            "wins_squad_constrained_agreement_pct": float(win_mean_b),
            "wins_squad_constrained_std_pct": float(win_std_b),
            "loss_squad_constrained_agreement_pct": float(loss_mean_b),
            "loss_squad_constrained_std_pct": float(loss_std_b),
            "delta_agreement_pct": float(win_mean_b - loss_mean_b),
            "welch_t_stat": float(t_stat_b),
            "welch_p_val": float(p_val_b),
            "mann_whitney_u": float(u_stat_b),
            "mann_whitney_p": float(mwu_p_b)
        },
        "format_summary": format_summary,
        "all_fixtures": records
    }
    json_path = os.path.join(Config.RESULTS_DIR, "winloss_availability_benchmark.json")
    with open(json_path, "w") as f:
        json.dump(out_json, f, indent=2)
    print(f"\nSaved benchmark results to {json_path}")

if __name__ == "__main__":
    run_evaluation()
