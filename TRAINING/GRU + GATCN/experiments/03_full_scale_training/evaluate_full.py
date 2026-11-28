import os
import sys
import json
import torch
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr
from torch_geometric.loader import DataLoader
import duckdb
from tqdm import tqdm

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.model import MultiFormat_GRU_GATCN
from src.india_pool import IndiaPlayerPool
from src.optimizer import PlayingXIOptimizer
from train_full import CompleteCricketDataset

def evaluate_regression_metrics(model, test_loader, device):
    """
    Computes regression metrics across all formats and per format:
    - MAE, RMSE, Pearson Correlation (r), Spearman Rank Correlation (rho)
    """
    model.eval()
    results = {
        "overall": {"runs": {"pred": [], "true": []}, "wkts": {"pred": [], "true": []}},
        "Test": {"runs": {"pred": [], "true": []}, "wkts": {"pred": [], "true": []}},
        "ODI": {"runs": {"pred": [], "true": []}, "wkts": {"pred": [], "true": []}},
        "T20": {"runs": {"pred": [], "true": []}, "wkts": {"pred": [], "true": []}},
    }
    
    fmt_rev_map = {0: "Test", 1: "ODI", 2: "T20"}
    
    with torch.no_grad():
        for batch in tqdm(test_loader, desc="Evaluating test set predictions"):
            batch = batch.to(device)
            ratings, pred_runs, pred_wkts, embeddings = model(batch.x_seq, batch.format_idx, batch.edge_index)
            
            p_runs = pred_runs.cpu().numpy()
            t_runs = batch.y[:, 0].cpu().numpy()
            p_wkts = pred_wkts.cpu().numpy()
            t_wkts = batch.y[:, 1].cpu().numpy()
            fmt_indices = batch.format_idx.cpu().numpy()
            
            results["overall"]["runs"]["pred"].extend(p_runs)
            results["overall"]["runs"]["true"].extend(t_runs)
            results["overall"]["wkts"]["pred"].extend(p_wkts)
            results["overall"]["wkts"]["true"].extend(t_wkts)
            
            for i in range(len(p_runs)):
                fmt_str = fmt_rev_map.get(fmt_indices[i], "T20")
                results[fmt_str]["runs"]["pred"].append(p_runs[i])
                results[fmt_str]["runs"]["true"].append(t_runs[i])
                results[fmt_str]["wkts"]["pred"].append(p_wkts[i])
                results[fmt_str]["wkts"]["true"].append(t_wkts[i])
                
    metrics_report = {}
    for scope in ["overall", "Test", "ODI", "T20"]:
        p_r = np.array(results[scope]["runs"]["pred"])
        t_r = np.array(results[scope]["runs"]["true"])
        p_w = np.array(results[scope]["wkts"]["pred"])
        t_w = np.array(results[scope]["wkts"]["true"])
        
        if len(p_r) == 0:
            continue
            
        r_mae = float(np.mean(np.abs(p_r - t_r)))
        r_rmse = float(np.sqrt(np.mean((p_r - t_r) ** 2)))
        r_corr, _ = pearsonr(p_r, t_r) if len(p_r) > 2 and np.std(p_r) > 0 else (0.0, 0.0)
        r_spear, _ = spearmanr(p_r, t_r) if len(p_r) > 2 and np.std(p_r) > 0 else (0.0, 0.0)
        
        w_mae = float(np.mean(np.abs(p_w - t_w)))
        w_rmse = float(np.sqrt(np.mean((p_w - t_w) ** 2)))
        w_corr, _ = pearsonr(p_w, t_w) if len(p_w) > 2 and np.std(p_w) > 0 else (0.0, 0.0)
        w_spear, _ = spearmanr(p_w, t_w) if len(p_w) > 2 and np.std(p_w) > 0 else (0.0, 0.0)
        
        metrics_report[scope] = {
            "sample_size": len(p_r),
            "batting_runs": {"mae": r_mae, "rmse": r_rmse, "pearson_r": float(r_corr), "spearman_rho": float(r_spear)},
            "bowling_wkts": {"mae": w_mae, "rmse": w_rmse, "pearson_r": float(w_corr), "spearman_rho": float(w_spear)}
        }
    return metrics_report

def evaluate_historical_team_selection(model, device):
    """
    Evaluates real-world Indian Team Selection Agreement:
    For actual historical Indian matches in the test set (2024-2026),
    how many players in the Model's Selected XI matched the actual historical Playing XI?
    """
    con = duckdb.connect()
    query = f"""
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
        ORDER BY start_date ASC
    """
    matches_df = con.execute(query).df()
    con.close()
    
    print(f"\nEvaluating Team Selection Agreement across {len(matches_df)} historical India matches (2024-2026)...")
    
    pool = IndiaPlayerPool()
    candidates = pool.get_candidate_pool(min_career_matches=5, active_since="2020-01-01")
    
    # Pre-select top contenders across roles
    role_quotas = {"BATTER": 10, "WICKETKEEPER": 4, "ALLROUNDER": 6, "PACE_BOWLER": 8, "SPIN_BOWLER": 4}
    top_candidates = []
    for role, quota in role_quotas.items():
        role_subset = candidates[candidates['tactical_role'] == role].head(quota)
        top_candidates.append(role_subset)
    cand_df = pd.concat(top_candidates).drop_duplicates(subset=['player_id']).reset_index(drop=True)
    N = len(cand_df)
    
    src = np.repeat(np.arange(N), N)
    dst = np.tile(np.arange(N), N)
    edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long, device=device)
    
    agreement_by_format = {"Test": [], "ODI": [], "T20": []}
    detailed_matches = []
    
    # Feature matrix proxy for candidate pool
    feat_matrix = np.zeros((N, Config.SEQUENCE_LENGTH, Config.INPUT_DIM), dtype=np.float32)
    for i, row in cand_df.iterrows():
        feat_matrix[i, :, 0] = row['career_runs'] / max(row['career_matches'], 1) / 30.0
        feat_matrix[i, :, 2] = row['career_sr'] / 130.0
        feat_matrix[i, :, 7] = row['career_wickets'] / max(row['career_matches'], 1)
        feat_matrix[i, :, 8] = row['career_econ'] / 8.0
    x_seq = torch.tensor(feat_matrix, device=device)
    
    lhb_mask = torch.tensor(cand_df['is_lhb'].values, device=device)
    b_class_map = {"PACE": 1, "SPIN": 2, "NONE": 0}
    b_classes = [b_class_map.get(c, 0) for c in cand_df['bowling_class'].values]
    
    with torch.no_grad():
        for _, match_row in matches_df.iterrows():
            fmt = match_row['match_format']
            fmt_idx = torch.tensor(Config.FORMAT_MAP.get(fmt, 2), device=device)
            
            ratings_tensor, pred_runs, pred_wkts, embeddings = model(x_seq, fmt_idx, edge_index)
            S_ij = model.extract_synergy_matrix(embeddings, lhb_mask, b_classes).cpu().numpy()
            ratings = ratings_tensor.cpu().numpy()
            ratings = 50.0 + (ratings - ratings.min()) / (ratings.max() - ratings.min() + 1e-6) * 45.0
            
            k_pace = 3 if fmt != "Test" else 4
            k_spin = 2 if fmt != "Test" else 1
            
            optimizer = PlayingXIOptimizer(cand_df, ratings, S_ij, synergy_weight=Config.SYNERGY_WEIGHT)
            opt_res = optimizer.solve(format_name=fmt, k_pace=k_pace, k_spin=k_spin)
            
            if opt_res is None:
                continue
                
            pred_xi_ids = set(opt_res["selected_xi"]["player_id"].values)
            actual_xi_ids = set(match_row["actual_xi_ids"])
            
            common_players = pred_xi_ids.intersection(actual_xi_ids)
            overlap_count = len(common_players)
            agreement_pct = (overlap_count / 11.0) * 100.0
            
            agreement_by_format[fmt].append(agreement_pct)
            detailed_matches.append({
                "match_id": match_row["match_id"],
                "format": fmt,
                "date": str(match_row["start_date"]),
                "opposition": match_row["opposition_team"],
                "venue": match_row["venue_name"],
                "overlap_count": overlap_count,
                "agreement_pct": agreement_pct,
                "matched_players": list(opt_res["selected_xi"][opt_res["selected_xi"]["player_id"].isin(common_players)]["canonical_name"].values)
            })
            
    summary = {}
    for fmt in ["Test", "ODI", "T20"]:
        vals = agreement_by_format[fmt]
        summary[fmt] = {
            "evaluated_matches": len(vals),
            "mean_agreement_pct": float(np.mean(vals)) if len(vals) > 0 else 0.0,
            "min_agreement_pct": float(np.min(vals)) if len(vals) > 0 else 0.0,
            "max_agreement_pct": float(np.max(vals)) if len(vals) > 0 else 0.0
        }
        
    all_vals = [m["agreement_pct"] for m in detailed_matches]
    summary["overall"] = {
        "total_evaluated_matches": len(all_vals),
        "mean_agreement_pct": float(np.mean(all_vals)) if len(all_vals) > 0 else 0.0
    }
    
    return summary, detailed_matches

def main():
    device = torch.device(Config.DEVICE)
    checkpoint_path = os.path.join(Config.CHECKPOINT_DIR, "best_gru_gatcn_100epochs.pt")
    
    if not os.path.exists(checkpoint_path):
        print(f"Waiting for checkpoint at {checkpoint_path}...")
        return
        
    print("=" * 75)
    print("  CRICENGINE AI — FULL EVALUATION & BENCHMARK SUITE")
    print("=" * 75)
    print(f"Device:           {device}")
    print(f"Checkpoint:       {checkpoint_path}")
    print("=" * 75 + "\n")
    
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    print(f"Loaded optimal checkpoint trained to Epoch {checkpoint['epoch']} (Best Val Loss: {checkpoint['best_val_loss']:.4f})")
    
    # Ingest Test Dataset
    test_dataset = CompleteCricketDataset(split="test", scaler_stats=checkpoint["scaler_stats"])
    test_loader = DataLoader(test_dataset, batch_size=Config.BATCH_SIZE, shuffle=False)
    
    # 1. Multi-metric regression evaluation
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
    
    print("\n[PART 1] Running multi-metric regression evaluation...")
    regression_metrics = evaluate_regression_metrics(model, test_loader, device)
    
    # 2. Historical Indian Team Selection Benchmark
    print("\n[PART 2] Running real-world Indian Team Selection agreement benchmark...")
    selection_summary, detailed_matches = evaluate_historical_team_selection(model, device)
    
    # Save complete evaluation output
    eval_results = {
        "best_epoch": checkpoint["epoch"],
        "best_val_loss": checkpoint["best_val_loss"],
        "regression_metrics_by_format": regression_metrics,
        "team_selection_agreement_summary": selection_summary,
        "sample_detailed_matches": detailed_matches[:10]
    }
    
    results_path = os.path.join(Config.RESULTS_DIR, "full_evaluation_results.json")
    with open(results_path, "w") as f:
        json.dump(eval_results, f, indent=2)
    print(f"\nSaved comprehensive evaluation report to: {results_path}")
    
    # Print formatted summary table
    print("\n" + "=" * 75)
    print("  OUT-OF-SAMPLE REGRESSION RESULTS ACROSS FORMATS (TEST SET 2024-2026)")
    print("=" * 75)
    print(f"{'Format':<10} {'Samples':<10} {'Runs MAE':<12} {'Runs r':<12} {'Wkts MAE':<12} {'Wkts r'}")
    print("-" * 75)
    for fmt, m in regression_metrics.items():
        print(f"{fmt:<10} {m['sample_size']:<10} {m['batting_runs']['mae']:<12.3f} {m['batting_runs']['pearson_r']:<12.3f} {m['bowling_wkts']['mae']:<12.3f} {m['bowling_wkts']['pearson_r']:.3f}")
    print("=" * 75)
    
    print("\n" + "=" * 75)
    print("  REAL-WORLD INDIAN TEAM SELECTION ACCURACY (AGREEMENT WITH BCCI PLAYING XI)")
    print("=" * 75)
    print(f"{'Format':<10} {'Matches Evaluated':<20} {'Mean Agreement %':<20} {'Overlap (Players/11)'}")
    print("-" * 75)
    for fmt in ["Test", "ODI", "T20"]:
        s = selection_summary[fmt]
        mean_p = s['mean_agreement_pct']
        avg_players = (mean_p / 100.0) * 11
        print(f"{fmt:<10} {s['evaluated_matches']:<20} {mean_p:<20.1f}% {avg_players:.1f} / 11 players")
    print("-" * 75)
    print(f"OVERALL MEAN AGREEMENT: {selection_summary['overall']['mean_agreement_pct']:.1f}% across {selection_summary['overall']['total_evaluated_matches']} matches!")
    print("=" * 75 + "\n")

if __name__ == "__main__":
    main()
