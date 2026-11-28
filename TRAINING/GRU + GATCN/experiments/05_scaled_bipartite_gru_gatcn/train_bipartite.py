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
from src.model import BipartiteScaled_GRU_GATCN


class BipartiteCricketDataset:
    """
    Constructs true Bipartite Spatio-Temporal Match Graphs (Team A <-> Team B only).
    Zero teammate-to-teammate cross edges in GATCN; strictly opposing confrontations.
    """
    def __init__(self, split="train", scaler_stats=None):
        self.seq_len = Config.SEQUENCE_LENGTH
        self.feature_cols = Config.FEATURE_COLS
        self.split = split

        con = duckdb.connect()
        query = f"""
            SELECT 
                player_id, match_id, match_format, start_date, team_name, opposition_team,
                {", ".join(self.feature_cols)}, runs_scored, wickets_credited
            FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/**/*.parquet')
            WHERE in_starting_xi = TRUE
            ORDER BY start_date ASC, match_id ASC
        """
        df = con.execute(query).df()
        con.close()

        for col in self.feature_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0).astype(np.float32)

        df['year'] = pd.to_datetime(df['start_date']).dt.year

        # Strictly fit scaler on TRAIN (<2023) rows only to eliminate distribution leakage
        if scaler_stats is None:
            train_rows = df[df['year'] < 2023]
            self.scaler_mean = train_rows[self.feature_cols].mean().values.astype(np.float32)
            self.scaler_std = train_rows[self.feature_cols].std().replace(0, 1.0).values.astype(np.float32)
        else:
            self.scaler_mean = scaler_stats['mean']
            self.scaler_std = scaler_stats['std']

        self.scaler_stats = {'mean': self.scaler_mean, 'std': self.scaler_std}
        norm_features = (df[self.feature_cols].values - self.scaler_mean) / self.scaler_std
        for i, col in enumerate(self.feature_cols):
            df[col] = norm_features[:, i]

        if split == "train":
            match_mask = df['year'] < 2023
        elif split == "val":
            match_mask = (df['year'] >= 2023) & (df['year'] < 2024)
        else:
            match_mask = df['year'] >= 2024

        df['format_idx'] = df['match_format'].map(Config.FORMAT_MAP).fillna(2).astype(int)

        player_histories = {}
        match_graphs = []
        grouped = df.groupby('match_id', sort=False)
        match_ids = df['match_id'].unique()
        format_counts = {"Test": 0, "ODI": 0, "T20": 0}

        for match_id in tqdm(match_ids, desc=f"Building Bipartite {split} graphs"):
            m_df = grouped.get_group(match_id)
            fmt = m_df['match_format'].iloc[0]
            is_in_split = match_mask[m_df.index[0]]
            num_players = len(m_df)
            if num_players < 14:
                continue

            p_features = m_df[self.feature_cols].values
            p_targets = m_df[['runs_scored', 'wickets_credited']].values
            p_ids = m_df['player_id'].values
            p_teams = m_df['team_name'].to_numpy(dtype=str)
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
                # TRUE BIPARTITE EDGES: connect only players on OPPOSING teams
                diff_team_mask = (p_teams[:, None] != p_teams[None, :])
                src, dst = np.where(diff_team_mask)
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
        print(f"[{split.upper()}] Built {len(self.graphs)} TRUE BIPARTITE graphs: {format_counts}")

    def __len__(self):
        return len(self.graphs)

    def __getitem__(self, idx):
        return self.graphs[idx]


def run_pass(model, loader, optimizer, criterion, device, train=True):
    model.train() if train else model.eval()
    total_loss, total_runs_mae, total_wkts_mae, total_nodes = 0.0, 0.0, 0.0, 0
    ctx = torch.enable_grad() if train else torch.no_grad()
    with ctx:
        for batch in loader:
            batch = batch.to(device)
            if train:
                optimizer.zero_grad()
            ratings, pred_runs, pred_wkts, _ = model(batch.x_seq, batch.format_idx, batch.edge_index)
            true_runs = batch.y[:, 0]
            true_wkts = batch.y[:, 1]
            true_impact = true_runs + true_wkts

            loss_runs = criterion(pred_runs, true_runs)
            loss_wkts = criterion(pred_wkts, true_wkts)
            loss_rating = criterion(ratings, true_impact)
            loss = loss_runs + 10.0 * loss_wkts + 0.5 * loss_rating

            if train:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), Config.GRAD_CLIP)
                optimizer.step()

            n = batch.y.size(0)
            total_loss += loss.item() * n
            total_runs_mae += torch.abs(pred_runs - true_runs).sum().item()
            total_wkts_mae += torch.abs(pred_wkts - true_wkts).sum().item()
            total_nodes += n
    return total_loss / total_nodes, total_runs_mae / total_nodes, total_wkts_mae / total_nodes


def main():
    torch.manual_seed(Config.SEED)
    np.random.seed(Config.SEED)
    device = torch.device(Config.DEVICE)

    print("=" * 75)
    print("  EXP 5: SCALED BIPARTITE GRU + GATCN TRAINING (OPPONENT EDGES ONLY)")
    print("=" * 75)
    print(f"Device: {device} | GRU Hidden: {Config.GRU_HIDDEN_DIM} | GAT Hidden: {Config.GAT_HIDDEN_DIM} ({Config.GAT_HEADS} heads)")

    train_dataset = BipartiteCricketDataset(split="train")
    val_dataset = BipartiteCricketDataset(split="val", scaler_stats=train_dataset.scaler_stats)
    train_loader = DataLoader(train_dataset, batch_size=Config.BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=Config.BATCH_SIZE, shuffle=False)

    model = BipartiteScaled_GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        format_emb_dim=Config.FORMAT_EMB_DIM,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gru_dropout=Config.GRU_DROPOUT,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS,
        gat_dropout=Config.GAT_DROPOUT
    ).to(device)

    total_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"Model initialized! Total Trainable Parameters: {total_params:,d}\n")

    optimizer = torch.optim.AdamW(model.parameters(), lr=Config.LEARNING_RATE, weight_decay=Config.WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=4)
    criterion = nn.SmoothL1Loss()

    history = {"train_loss": [], "val_loss": [], "train_runs_mae": [], "val_runs_mae": [], "train_wkts_mae": [], "val_wkts_mae": []}
    best_val_loss = float('inf')
    best_epoch = 0
    patience_counter = 0
    best_ckpt = os.path.join(Config.CHECKPOINT_DIR, "best_bipartite_scaled.pt")

    t0 = time.time()
    for epoch in range(1, Config.EPOCHS + 1):
        ep_start = time.time()
        t_loss, t_rmae, t_wmae = run_pass(model, train_loader, optimizer, criterion, device, train=True)
        v_loss, v_rmae, v_wmae = run_pass(model, val_loader, optimizer, criterion, device, train=False)
        scheduler.step(v_loss)
        lr = optimizer.param_groups[0]['lr']

        history["train_loss"].append(t_loss); history["val_loss"].append(v_loss)
        history["train_runs_mae"].append(t_rmae); history["val_runs_mae"].append(v_rmae)
        history["train_wkts_mae"].append(t_wmae); history["val_wkts_mae"].append(v_wmae)

        print(f"Epoch [{epoch:03d}/{Config.EPOCHS:03d}] ({time.time()-ep_start:.1f}s) Train Loss: {t_loss:.4f} | Val Loss: {v_loss:.4f} | Runs MAE(z): {v_rmae:.3f} | Wkts MAE(z): {v_wmae:.3f} | LR: {lr:.1e}")

        if v_loss < best_val_loss:
            best_val_loss = v_loss
            best_epoch = epoch
            patience_counter = 0
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "scaler_stats": train_dataset.scaler_stats,
                "best_val_loss": best_val_loss,
                "total_params": total_params,
            }, best_ckpt)
            print(f"  --> [NEW BEST] Saved Epoch {epoch} (Val Loss: {best_val_loss:.4f})")
        else:
            patience_counter += 1
            if patience_counter >= Config.PATIENCE:
                print(f"\n[EARLY STOPPING] Best Epoch: {best_epoch} (Val Loss: {best_val_loss:.4f})")
                break

    print(f"Finished in {(time.time()-t0)/60:.2f} mins.")
    with open(os.path.join(Config.RESULTS_DIR, "training_metrics_bipartite.json"), "w") as f:
        json.dump(history, f, indent=2)

    plt.figure(figsize=(12, 5))
    ep_range = range(1, len(history["train_loss"]) + 1)
    plt.subplot(1, 2, 1)
    plt.plot(ep_range, history["train_loss"], label="Train Loss", color="royalblue", lw=2)
    plt.plot(ep_range, history["val_loss"], label="Val Loss", color="crimson", lw=2)
    plt.title(f"Bipartite Scaled GRU+GATCN ({total_params:,d} params)", fontweight="bold")
    plt.xlabel("Epoch"); plt.ylabel("Multi-Task Loss"); plt.grid(True, linestyle="--", alpha=0.6); plt.legend()

    plt.subplot(1, 2, 2)
    plt.plot(ep_range, [r * train_dataset.scaler_std[0] for r in history["val_runs_mae"]], label="Val Runs MAE (Actual Runs)", color="darkorange", lw=2)
    plt.plot(ep_range, [w * train_dataset.scaler_std[7] * 10 for w in history["val_wkts_mae"]], label="Val Wickets MAE (x10 Wkts)", color="forestgreen", lw=2)
    plt.title("Validation Error (Real Units)", fontweight="bold")
    plt.xlabel("Epoch"); plt.ylabel("Mean Absolute Error"); plt.grid(True, linestyle="--", alpha=0.6); plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(Config.RESULTS_DIR, "training_curves_bipartite.png"), dpi=200)
    plt.close()


if __name__ == "__main__":
    main()
