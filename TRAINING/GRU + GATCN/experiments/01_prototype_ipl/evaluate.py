import os
import torch
import numpy as np
import pandas as pd
from torch_geometric.loader import DataLoader
from src.config import Config
from src.dataset import CricketMatchGraphDataset
from src.model import GRU_GATCN

def run_evaluation():
    device = torch.device(Config.DEVICE)
    checkpoint_path = "checkpoints/best_gru_gatcn_ipl.pt"
    
    if not os.path.exists(checkpoint_path):
        print(f"Checkpoint not found at {checkpoint_path}")
        return
        
    print("Loading best checkpoint...")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    
    model = GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS,
        output_dim=Config.OUTPUT_DIM
    ).to(device)
    
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    print(f"Loaded model trained up to Epoch {checkpoint['epoch']} with Val Loss: {checkpoint['best_val_loss']:.4f}")
    
    # Load Test dataset (2024 to 2026 matches)
    test_dataset = CricketMatchGraphDataset(
        competition="IPL",
        split="test",
        scaler_stats=checkpoint["scaler_stats"]
    )
    test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False)
    
    print(f"\nEvaluating on {len(test_dataset)} out-of-sample Test Match Graphs (2024–2026)...")
    
    all_pred_runs, all_true_runs = [], []
    all_pred_wkts, all_true_wkts = [], []
    
    with torch.no_grad():
        for batch in test_loader:
            batch = batch.to(device)
            preds, embeddings = model(batch.x_seq, batch.edge_index)
            
            all_pred_runs.extend(preds[:, 0].cpu().numpy())
            all_true_runs.extend(batch.y[:, 0].cpu().numpy())
            all_pred_wkts.extend(preds[:, 1].cpu().numpy())
            all_true_wkts.extend(batch.y[:, 1].cpu().numpy())
            
    all_pred_runs = np.array(all_pred_runs)
    all_true_runs = np.array(all_true_runs)
    all_pred_wkts = np.array(all_pred_wkts)
    all_true_wkts = np.array(all_true_wkts)
    
    runs_mae = np.mean(np.abs(all_pred_runs - all_true_runs))
    runs_rmse = np.sqrt(np.mean((all_pred_runs - all_true_runs) ** 2))
    wkts_mae = np.mean(np.abs(all_pred_wkts - all_true_wkts))
    wkts_rmse = np.sqrt(np.mean((all_pred_wkts - all_true_wkts) ** 2))
    
    print("\n" + "=" * 60)
    print("  OUT-OF-SAMPLE TEST SET EVALUATION RESULTS (IPL 2024–2026)")
    print("=" * 60)
    print(f"Total Test Player-Match Inferences: {len(all_pred_runs):,d}")
    print(f"Batting Runs MAE:   {runs_mae:.2f}")
    print(f"Batting Runs RMSE:  {runs_rmse:.2f}")
    print(f"Bowling Wkts MAE:   {wkts_mae:.3f}")
    print(f"Bowling Wkts RMSE:  {wkts_rmse:.3f}")
    print("=" * 60 + "\n")

if __name__ == "__main__":
    run_evaluation()
