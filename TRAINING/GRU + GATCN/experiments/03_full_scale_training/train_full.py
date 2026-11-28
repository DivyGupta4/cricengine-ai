import os
import sys
import time
import json
import torch
import torch.nn as nn
from torch_geometric.loader import DataLoader
from torch_geometric.data import Data
import duckdb
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from tqdm import tqdm

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.model import MultiFormat_GRU_GATCN

class CompleteCricketDataset:
    """
    Ingests the entire multi-format cricket dataset (Tests, ODIs, T20s)
    without any sampling caps or omissions.
    """
    def __init__(self, split="train", scaler_stats=None):
        self.seq_len = Config.SEQUENCE_LENGTH
        self.feature_cols = Config.FEATURE_COLS
        self.split = split
        con = duckdb.connect()
        
        query = f"""
            SELECT 
                player_id,
                match_id,
                match_format,
                competition_name,
                competition_tier,
                start_date,
                team_name,
                opposition_team,
                {", ".join(self.feature_cols)},
                runs_scored,
                wickets_credited
            FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
            WHERE in_starting_xi = TRUE
            ORDER BY start_date ASC, match_id ASC
        """
        print(f"Loading full dataset from data lake for [{split.upper()}] split...")
        df = con.execute(query).df()
        con.close()
        
        # Clean null values
        for col in self.feature_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0).astype(np.float32)
        df['runs_scored'] = pd.to_numeric(df['runs_scored'], errors='coerce').fillna(0.0).astype(np.float32)
        df['wickets_credited'] = pd.to_numeric(df['wickets_credited'], errors='coerce').fillna(0.0).astype(np.float32)
        
        # Normalization
        if scaler_stats is None:
            self.scaler_mean = df[self.feature_cols].mean().values.astype(np.float32)
            self.scaler_std = df[self.feature_cols].std().replace(0, 1.0).values.astype(np.float32)
        else:
            self.scaler_mean = scaler_stats['mean']
            self.scaler_std = scaler_stats['std']
            
        self.scaler_stats = {'mean': self.scaler_mean, 'std': self.scaler_std}
        norm_features = (df[self.feature_cols].values - self.scaler_mean) / self.scaler_std
        for i, col in enumerate(self.feature_cols):
            df[col] = norm_features[:, i]
            
        # Chronological Split
        df['year'] = pd.to_datetime(df['start_date']).dt.year
        if split == "train":
            match_mask = df['year'] < 2023
        elif split == "val":
            match_mask = (df['year'] >= 2023) & (df['year'] < 2024)
        else:
            match_mask = df['year'] >= 2024
            
        df['format_idx'] = df['match_format'].map(Config.FORMAT_MAP).fillna(2).astype(int)
        
        # Build Spatio-Temporal Match Graphs
        print(f"Building temporal history & match graphs for {df['match_id'].nunique()} matches...")
        player_histories = {}
        match_graphs = []
        
        grouped = df.groupby('match_id', sort=False)
        match_ids = df['match_id'].unique()
        format_counts = {"Test": 0, "ODI": 0, "T20": 0}
        
        for match_id in tqdm(match_ids, desc=f"Constructing {split} graphs"):
            m_df = grouped.get_group(match_id)
            fmt = m_df['match_format'].iloc[0]
            is_in_split = match_mask[m_df.index[0]]
            num_players = len(m_df)
            
            if num_players < 14:
                continue
                
            p_features = m_df[self.feature_cols].values
            p_targets = m_df[['runs_scored', 'wickets_credited']].values
            p_ids = m_df['player_id'].values
            fmt_idx = m_df['format_idx'].iloc[0]
            
            match_x_seq = []
            for i, pid in enumerate(p_ids):
                hist = player_histories.get(pid, [])
                if len(hist) == 0:
                    seq = np.zeros((self.seq_len, len(self.feature_cols)), dtype=np.float32)
                elif len(hist) < self.seq_len:
                    pad = np.zeros((self.seq_len - len(hist), len(self.feature_cols)), dtype=np.float32)
                    seq = np.vstack([pad, hist])
                else:
                    seq = np.array(hist[-self.seq_len:], dtype=np.float32)
                match_x_seq.append(seq)
                
                if pid not in player_histories:
                    player_histories[pid] = []
                player_histories[pid].append(p_features[i])
                
            if is_in_split:
                format_counts[fmt] = format_counts.get(fmt, 0) + 1
                src = np.repeat(np.arange(num_players), num_players)
                dst = np.tile(np.arange(num_players), num_players)
                edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long)
                
                graph_data = Data(
                    x_seq=torch.tensor(np.array(match_x_seq, dtype=np.float32)),
                    format_idx=torch.full((num_players,), fmt_idx, dtype=torch.long),
                    edge_index=edge_index,
                    y=torch.tensor(p_targets, dtype=torch.float32),
                    num_nodes=num_players,
                    match_id=match_id
                )
                match_graphs.append(graph_data)
                
        self.graphs = match_graphs
        print(f"[{split.upper()}] Final dataset contains {len(self.graphs)} match graphs: {format_counts}")

    def __len__(self):
        return len(self.graphs)

    def __getitem__(self, idx):
        return self.graphs[idx]

def train_epoch(model, loader, optimizer, criterion, device):
    model.train()
    total_loss, total_runs_mae, total_wkts_mae, total_nodes = 0.0, 0.0, 0.0, 0
    for batch in loader:
        batch = batch.to(device)
        optimizer.zero_grad()
        ratings, pred_runs, pred_wkts, embeddings = model(batch.x_seq, batch.format_idx, batch.edge_index)
        
        true_runs = batch.y[:, 0]
        true_wkts = batch.y[:, 1]
        
        loss_runs = criterion(pred_runs, true_runs)
        loss_wkts = criterion(pred_wkts, true_wkts)
        loss = loss_runs + 10.0 * loss_wkts
        loss.backward()
        
        torch.nn.utils.clip_grad_norm_(model.parameters(), Config.GRAD_CLIP)
        optimizer.step()
        
        n = batch.y.size(0)
        total_loss += loss.item() * n
        total_runs_mae += torch.abs(pred_runs - true_runs).sum().item()
        total_wkts_mae += torch.abs(pred_wkts - true_wkts).sum().item()
        total_nodes += n
    return total_loss / total_nodes, total_runs_mae / total_nodes, total_wkts_mae / total_nodes

def evaluate(model, loader, criterion, device):
    model.eval()
    total_loss, total_runs_mae, total_wkts_mae, total_nodes = 0.0, 0.0, 0.0, 0
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device)
            ratings, pred_runs, pred_wkts, embeddings = model(batch.x_seq, batch.format_idx, batch.edge_index)
            true_runs = batch.y[:, 0]
            true_wkts = batch.y[:, 1]
            
            loss_runs = criterion(pred_runs, true_runs)
            loss_wkts = criterion(pred_wkts, true_wkts)
            loss = loss_runs + 10.0 * loss_wkts
            
            n = batch.y.size(0)
            total_loss += loss.item() * n
            total_runs_mae += torch.abs(pred_runs - true_runs).sum().item()
            total_wkts_mae += torch.abs(pred_wkts - true_wkts).sum().item()
            total_nodes += n
    return total_loss / total_nodes, total_runs_mae / total_nodes, total_wkts_mae / total_nodes

def main():
    device = torch.device(Config.DEVICE)
    print("=" * 75)
    print("  CRICENGINE AI — FULL-SCALE TRAINING PIPELINE (100 EPOCHS)")
    print("=" * 75)
    print(f"Device:           {device}")
    print(f"Batch Size:       {Config.BATCH_SIZE}")
    print(f"Target Epochs:    {Config.EPOCHS}")
    print(f"Early Stopping:   Patience = {Config.PATIENCE}")
    print("=" * 75 + "\n")
    
    # 1. Datasets
    train_dataset = CompleteCricketDataset(split="train")
    val_dataset = CompleteCricketDataset(split="val", scaler_stats=train_dataset.scaler_stats)
    
    train_loader = DataLoader(train_dataset, batch_size=Config.BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=Config.BATCH_SIZE, shuffle=False)
    
    # 2. Model
    model = MultiFormat_GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        format_emb_dim=16,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS
    ).to(device)
    
    total_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"\nModel initialized! Total Trainable Parameters: {total_params:,d}\n")
    
    optimizer = torch.optim.AdamW(model.parameters(), lr=Config.LEARNING_RATE, weight_decay=Config.WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=4)
    criterion = nn.SmoothL1Loss()
    
    history = {
        "train_loss": [], "val_loss": [],
        "train_runs_mae": [], "val_runs_mae": [],
        "train_wkts_mae": [], "val_wkts_mae": []
    }
    
    best_val_loss = float('inf')
    best_epoch = 0
    patience_counter = 0
    best_checkpoint_path = os.path.join(Config.CHECKPOINT_DIR, "best_gru_gatcn_100epochs.pt")
    
    start_time = time.time()
    for epoch in range(1, Config.EPOCHS + 1):
        ep_start = time.time()
        t_loss, t_runs_mae, t_wkts_mae = train_epoch(model, train_loader, optimizer, criterion, device)
        v_loss, v_runs_mae, v_wkts_mae = evaluate(model, val_loader, criterion, device)
        
        scheduler.step(v_loss)
        current_lr = optimizer.param_groups[0]['lr']
        ep_duration = time.time() - ep_start
        
        history["train_loss"].append(t_loss)
        history["val_loss"].append(v_loss)
        history["train_runs_mae"].append(t_runs_mae)
        history["val_runs_mae"].append(v_runs_mae)
        history["train_wkts_mae"].append(t_wkts_mae)
        history["val_wkts_mae"].append(v_wkts_mae)
        
        print(f"Epoch [{epoch:03d}/{Config.EPOCHS:03d}] ({ep_duration:.1f}s) "
              f"Train Loss: {t_loss:.4f} | Val Loss: {v_loss:.4f} | "
              f"Runs MAE: {v_runs_mae:.2f} | Wkts MAE: {v_wkts_mae:.3f} | LR: {current_lr:.1e}")
        
        if v_loss < best_val_loss:
            best_val_loss = v_loss
            best_epoch = epoch
            patience_counter = 0
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "scaler_stats": train_dataset.scaler_stats,
                "best_val_loss": best_val_loss,
                "config": {
                    "input_dim": Config.INPUT_DIM,
                    "gru_hidden_dim": Config.GRU_HIDDEN_DIM,
                    "gat_hidden_dim": Config.GAT_HIDDEN_DIM
                }
            }, best_checkpoint_path)
            print(f"  --> [NEW BEST] Checkpoint saved at Epoch {epoch} (Val Loss: {best_val_loss:.4f})")
        else:
            patience_counter += 1
            if patience_counter >= Config.PATIENCE:
                print(f"\n[EARLY STOPPING TRIGGERED] No validation improvement for {Config.PATIENCE} consecutive epochs.")
                print(f"Optimal checkpoint was saved at Epoch {best_epoch} with Val Loss: {best_val_loss:.4f}")
                break
                
    total_time = (time.time() - start_time) / 60
    print(f"\nTraining process finished in {total_time:.2f} minutes.")
    
    # Save training metrics
    metrics_path = os.path.join(Config.RESULTS_DIR, "training_metrics_100epochs.json")
    with open(metrics_path, "w") as f:
        json.dump(history, f, indent=2)
    print(f"Saved full training metrics to {metrics_path}")
    
    # Generate Training Curves
    plt.figure(figsize=(12, 5))
    actual_epochs = len(history["train_loss"])
    
    plt.subplot(1, 2, 1)
    plt.plot(range(1, actual_epochs + 1), history["train_loss"], label="Train Loss", color="royalblue", lw=2)
    plt.plot(range(1, actual_epochs + 1), history["val_loss"], label="Val Loss", color="crimson", lw=2)
    plt.title("Multi-Task Loss (100 Epochs)", fontsize=12, fontweight="bold")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.legend()
    
    plt.subplot(1, 2, 2)
    plt.plot(range(1, actual_epochs + 1), history["val_runs_mae"], label="Batting Runs MAE", color="darkorange", lw=2)
    plt.plot(range(1, actual_epochs + 1), [w * 10 for w in history["val_wkts_mae"]], label="Bowling Wickets MAE (x10)", color="forestgreen", lw=2)
    plt.title("Validation Error Curves", fontsize=12, fontweight="bold")
    plt.xlabel("Epoch")
    plt.ylabel("Mean Absolute Error")
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.legend()
    
    plot_path = os.path.join(Config.RESULTS_DIR, "training_curves_100epochs.png")
    plt.tight_layout()
    plt.savefig(plot_path, dpi=200)
    plt.close()
    print(f"Saved training curves to {plot_path}")

if __name__ == "__main__":
    main()
