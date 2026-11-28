import os
import sys
import argparse
import torch
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.india_pool import IndiaPlayerPool
from src.model import MultiFormat_GRU_GATCN
from src.optimizer import PlayingXIOptimizer

def parse_args():
    parser = argparse.ArgumentParser(description="Select Optimal Indian Playing XI using GRU+GATCN & MILP")
    parser.add_argument("--format", type=str, default="T20", choices=["Test", "ODI", "T20"],
                        help="Match format (Test, ODI, T20)")
    parser.add_argument("--opposition", type=str, default="Australia",
                        help="Opposition international team (e.g., Australia, England, South Africa)")
    parser.add_argument("--venue", type=str, default="M. Chinnaswamy Stadium, Bengaluru",
                        help="Match venue")
    parser.add_argument("--pitch", type=str, default="balanced", choices=["balanced", "green_top", "turning_track", "flat_deck"],
                        help="Pitch condition: balanced, green_top (pace heavy), turning_track (spin heavy), flat_deck")
    return parser.parse_args()

def main():
    args = parse_args()
    device = torch.device(Config.DEVICE)
    
    print("\n" + "=" * 75)
    print("  CRICENGINE AI — INDIAN PLAYING XI OPTIMIZATION SYSTEM")
    print("=" * 75)
    print(f"Target Selection: Indian Cricket Team (ICT)")
    print(f"Format:           {args.format}")
    print(f"Opposition:       {args.opposition}")
    print(f"Venue:            {args.venue}")
    print(f"Pitch Condition:  {args.pitch.upper()}")
    print("=" * 75 + "\n")
    
    # 1. Load Eligible Indian Candidate Pool
    pool = IndiaPlayerPool()
    candidates = pool.get_candidate_pool(min_career_matches=10, active_since="2020-01-01")
    
    # Shortlist top 30 active in-form contenders across all roles
    top_candidates = []
    # Ensure sufficient candidates in each role
    role_quotas = {"BATTER": 10, "WICKETKEEPER": 4, "ALLROUNDER": 6, "PACE_BOWLER": 8, "SPIN_BOWLER": 4}
    for role, quota in role_quotas.items():
        role_subset = candidates[candidates['tactical_role'] == role].head(quota)
        top_candidates.append(role_subset)
    cand_df = pd.concat(top_candidates).drop_duplicates(subset=['player_id']).reset_index(drop=True)
    N = len(cand_df)
    print(f"Shortlisted {N} active Indian contenders for tactical optimization:")
    for role in role_quotas:
        cnt = (cand_df['tactical_role'] == role).sum()
        print(f"  - {role:<15}: {cnt} candidates")
    print()
    
    # 2. Load Multi-Format GRU + GATCN Model
    model = MultiFormat_GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        format_emb_dim=16,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS
    ).to(device)
    
    checkpoint_path = os.path.join(Config.CHECKPOINT_DIR, "best_multiformat_gru_gatcn.pt")
    if os.path.exists(checkpoint_path):
        chk = torch.load(checkpoint_path, map_location=device, weights_only=False)
        model.load_state_dict(chk["model_state_dict"])
        print(f"Loaded trained Multi-Format GRU+GATCN checkpoint (Val Loss: {chk['best_val_loss']:.4f})")
    else:
        print("Using initialized model state for architectural inference demonstration.")
        
    model.eval()
    
    # 3. Formulate Candidate Graph & Temporal History
    fmt_idx = torch.tensor(Config.FORMAT_MAP[args.format], device=device)
    
    # Ingest candidate feature matrix
    feat_matrix = np.zeros((N, Config.SEQUENCE_LENGTH, Config.INPUT_DIM), dtype=np.float32)
    for i, row in cand_df.iterrows():
        # Feature mock representation using career velocity
        feat_matrix[i, :, 0] = row['career_runs'] / max(row['career_matches'], 1) / 30.0 # Runs proxy
        feat_matrix[i, :, 2] = row['career_sr'] / 130.0 # SR proxy
        feat_matrix[i, :, 7] = row['career_wickets'] / max(row['career_matches'], 1) # Wkts proxy
        feat_matrix[i, :, 8] = row['career_econ'] / 8.0 # Econ proxy
        
    x_seq = torch.tensor(feat_matrix, device=device)
    src = np.repeat(np.arange(N), N)
    dst = np.tile(np.arange(N), N)
    edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long, device=device)
    
    with torch.no_grad():
        ratings_tensor, pred_runs, pred_wkts, embeddings = model(x_seq, fmt_idx, edge_index)
        
        # Calculate Pairwise Synergy Matrix S_ij
        lhb_mask = torch.tensor(cand_df['is_lhb'].values, device=device)
        b_class_map = {"PACE": 1, "SPIN": 2, "NONE": 0}
        b_classes = [b_class_map.get(c, 0) for c in cand_df['bowling_class'].values]
        
        S_ij = model.extract_synergy_matrix(embeddings, lhb_mask, b_classes).cpu().numpy()
        ratings = ratings_tensor.cpu().numpy()
        
    # Scale ratings to intuitive [40, 95] scale for tactical evaluation
    ratings = 50.0 + (ratings - ratings.min()) / (ratings.max() - ratings.min() + 1e-6) * 45.0
    
    # 4. Configure Tactical Venue & Pitch Constraints
    if args.pitch == "green_top":
        k_pace = 4 if args.format == "Test" else 3
        k_spin = 1
    elif args.pitch == "turning_track":
        k_pace = 2
        k_spin = 3 if args.format in ["Test", "ODI"] else 2
    else: # balanced / flat deck
        k_pace = 3
        k_spin = 2
        
    # 5. Solve Constrained Optimization
    optimizer = PlayingXIOptimizer(
        candidate_df=cand_df,
        ratings=ratings,
        synergy_matrix=S_ij,
        synergy_weight=Config.SYNERGY_WEIGHT
    )
    
    result = optimizer.solve(
        format_name=args.format,
        k_pace=k_pace,
        k_spin=k_spin,
        min_keepers=Config.MIN_WICKETKEEPERS,
        min_bowlers=Config.MIN_BOWLERS
    )
    
    if result is None:
        print("Optimization failed to find a feasible lineup satisfying constraints.")
        return
        
    xi_df = result["selected_xi"]
    
    print("-" * 75)
    print(f"  OPTIMAL PLAYING XI SELECTED (Composite Team Score: {result['composite_team_score']:.2f})")
    print(f"  Total Neural Skill: {result['total_team_rating']:.2f} | Team Pairwise Synergy: {result['total_team_synergy']:.2f}")
    print("-" * 75)
    
    # Formatted Lineup Display
    print(f"{'Pos':<4} {'Player Name':<20} {'Role':<15} {'Bat Hand':<12} {'Bowling Style':<18} {'Neural Elo'}")
    print("-" * 75)
    for idx, row in xi_df.iterrows():
        b_hand = "LHB" if row['is_lhb'] else "RHB"
        print(f"#{idx+1:<3} {row['canonical_name']:<20} {row['tactical_role']:<15} {b_hand:<12} {row['bowling_class']:<18} {row['player_rating']:.1f}")
        
    print("-" * 75)
    print("\nTactical Balance Audit:")
    print(f"  - Wicketkeepers:    {(xi_df['tactical_role'] == 'WICKETKEEPER').sum()} (Required >= 1)")
    print(f"  - Bowling Options:  {(xi_df['tactical_role'].isin(['PACE_BOWLER', 'SPIN_BOWLER', 'ALLROUNDER'])).sum()} (Required >= 5)")
    print(f"  - Pace Bowlers:     {(xi_df['bowling_class'] == 'PACE').sum()} (Pitch Required >= {k_pace})")
    print(f"  - Spin Bowlers:     {(xi_df['bowling_class'] == 'SPIN').sum()} (Pitch Required >= {k_spin})")
    print(f"  - Left-Hand Batters:{(xi_df['is_lhb']).sum()} (Pairwise disruption synergy applied)")
    print("=" * 75 + "\n")

if __name__ == "__main__":
    main()
