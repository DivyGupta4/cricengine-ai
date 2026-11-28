import os
import sys
import time
import argparse
import json
import torch
import torch.nn as nn
from torch_geometric.loader import DataLoader
from torch_geometric.data import Data
import duckdb
import numpy as np
import pandas as pd
from tqdm import tqdm

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from src.config import Config
from src.model import MultiFormat_GRU_GATCN

class MultiFormatMatchGraphDataset:
    """
    Ingests all cricket formats (Test, ODI, T20) with format condition tokens.
    """
    def __init__(self, split="train", scaler_stats=None, max_matches_per_format=800):
        self.seq_len = Config.SEQUENCE_LENGTH
        self.feature_cols = Config.FEATURE_COLS
        self.split = split
        con = duckdb.connect()
        
        # Load all formats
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
        print(f"Ingesting multi-format data lake ({split} split)...")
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
            
        # Format index mapping
        df['format_idx'] = df['match_format'].map(Config.FORMAT_MAP).fillna(2).astype(int)
        
        # Build Match Graphs with format tokens
        print(f"Indexing multi-format temporal graphs across {df['match_id'].nunique()} matches...")
        player_histories = {}
        match_graphs = []
        
        grouped = df.groupby('match_id', sort=False)
        match_ids = df['match_id'].unique()
        
        # Sample balanced across formats if needed
        format_counts = {"Test": 0, "ODI": 0, "T20": 0}
        
        for match_id in tqdm(match_ids, desc=f"Building {split} graphs"):
            m_df = grouped.get_group(match_id)
            fmt = m_df['match_format'].iloc[0]
            
            if split == "train" and max_matches_per_format and format_counts.get(fmt, 0) >= max_matches_per_format:
                continue
                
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
        print(f"Constructed {len(self.graphs)} match graphs across formats: {format_counts}")

    def __len__(self):
        return len(self.graphs)

    def __getitem__(self, idx):
        return self.graphs[idx]

def train_epoch(model, loader, optimizer, criterion, device):
    model.train()
    total_loss, total_nodes = 0.0, 0
    for batch in loader:
        batch = batch.to(device)
        optimizer.zero_grad()
        ratings, pred_runs, pred_wkts, embeddings = model(batch.x_seq, batch.format_idx, batch.edge_index)
        
        loss_runs = criterion(pred_runs, batch.y[:, 0])
        loss_wkts = criterion(pred_wkts, batch.y[:, 1])
        loss = loss_runs + 10.0 * loss_wkts
        loss.backward()
        
        torch.nn.utils.clip_grad_norm_(model.parameters(), Config.GRAD_CLIP)
        optimizer.step()
        
        n = batch.y.size(0)
        total_loss += loss.item() * n
        total_nodes += n
    return total_loss / total_nodes

def evaluate(model, loader, criterion, device):
    model.eval()
    total_loss, total_nodes = 0.0, 0
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device)
            ratings, pred_runs, pred_wkts, embeddings = model(batch.x_seq, batch.format_idx, batch.edge_index)
            loss_runs = criterion(pred_runs, batch.y[:, 0])
            loss_wkts = criterion(pred_wkts, batch.y[:, 1])
            loss = loss_runs + 10.0 * loss_wkts
            n = batch.y.size(0)
            total_loss += loss.item() * n
            total_nodes += n
    return total_loss / total_nodes

def main():
    device = torch.device(Config.DEVICE)
    print("=" * 70)
    print("  MULTI-FORMAT CRICKET DEEP RATING & SYNERGY ENGINE")
    print("=" * 70)
    print(f"Device:           {device}")
    print(f"Formats:          Tests, ODIs, T20s")
    print("=" * 70)
    
    train_dataset = MultiFormatMatchGraphDataset(split="train")
    val_dataset = MultiFormatMatchGraphDataset(split="val", scaler_stats=train_dataset.scaler_stats)
    
    train_loader = DataLoader(train_dataset, batch_size=Config.BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=Config.BATCH_SIZE, shuffle=False)
    
    model = MultiFormat_GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        format_emb_dim=16,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS
    ).to(device)
    
    optimizer = torch.optim.AdamW(model.parameters(), lr=Config.LEARNING_RATE, weight_decay=Config.WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=2)
    criterion = nn.SmoothL1Loss()
    
    best_val_loss = float('inf')
    best_path = os.path.join(Config.CHECKPOINT_DIR, "best_multiformat_gru_gatcn.pt")
    
    for epoch in range(1, Config.EPOCHS + 1):
        t_loss = train_epoch(model, train_loader, optimizer, criterion, device)
        v_loss = evaluate(model, val_loader, criterion, device)
        scheduler.step(v_loss)
        
        print(f"Epoch [{epoch:02d}/{Config.EPOCHS:02d}] Train Loss: {t_loss:.4f} | Val Loss: {v_loss:.4f}")
        if v_loss < best_val_loss:
            best_val_loss = v_loss
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "scaler_stats": train_dataset.scaler_stats,
                "best_val_loss": best_val_loss
            }, best_path)
            print(f"  --> Best Checkpoint saved to: {best_path}")
            
    print("\nMulti-Format GRU + GATCN Training Completed Successfully!")

if __name__ == "__main__":
    main()
