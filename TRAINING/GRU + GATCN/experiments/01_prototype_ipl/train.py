import os
import time
import argparse
import json
import torch
import torch.nn as nn
from torch_geometric.loader import DataLoader
import matplotlib.pyplot as plt
from tqdm import tqdm

from src.config import Config
from src.dataset import CricketMatchGraphDataset
from src.model import GRU_GATCN

def parse_args():
    parser = argparse.ArgumentParser(description="Train GRU + GATCN for Cricket Player Evaluation")
    parser.add_argument("--competition", type=str, default="IPL", choices=["IPL", "T20I", "SMAT", "all"],
                        help="Competition to train on (default: IPL for fast prototyping)")
    parser.add_argument("--epochs", type=int, default=15, help="Number of training epochs")
    parser.add_argument("--batch_size", type=int, default=16, help="Batch size (number of match graphs)")
    parser.add_argument("--lr", type=float, default=1e-3, help="Learning rate")
    return parser.parse_args()

def train_epoch(model, dataloader, optimizer, criterion_runs, criterion_wkts, device):
    model.train()
    total_loss = 0.0
    total_runs_mae = 0.0
    total_wkts_mae = 0.0
    total_nodes = 0
    
    for batch in dataloader:
        batch = batch.to(device)
        optimizer.zero_grad()
        
        preds, embeddings = model(batch.x_seq, batch.edge_index)
        
        pred_runs = preds[:, 0]
        pred_wkts = preds[:, 1]
        true_runs = batch.y[:, 0]
        true_wkts = batch.y[:, 1]
        
        loss_runs = criterion_runs(pred_runs, true_runs)
        loss_wkts = criterion_wkts(pred_wkts, true_wkts)
        
        # Combined multi-task loss with bowling scale weighting
        loss = loss_runs + 10.0 * loss_wkts
        loss.backward()
        
        torch.nn.utils.clip_grad_norm_(model.parameters(), Config.GRAD_CLIP)
        optimizer.step()
        
        num_nodes = batch.y.size(0)
        total_loss += loss.item() * num_nodes
        total_runs_mae += torch.abs(pred_runs - true_runs).sum().item()
        total_wkts_mae += torch.abs(pred_wkts - true_wkts).sum().item()
        total_nodes += num_nodes
        
    return total_loss / total_nodes, total_runs_mae / total_nodes, total_wkts_mae / total_nodes

def evaluate(model, dataloader, criterion_runs, criterion_wkts, device):
    model.eval()
    total_loss = 0.0
    total_runs_mae = 0.0
    total_wkts_mae = 0.0
    total_nodes = 0
    
    with torch.no_grad():
        for batch in dataloader:
            batch = batch.to(device)
            preds, embeddings = model(batch.x_seq, batch.edge_index)
            
            pred_runs = preds[:, 0]
            pred_wkts = preds[:, 1]
            true_runs = batch.y[:, 0]
            true_wkts = batch.y[:, 1]
            
            loss_runs = criterion_runs(pred_runs, true_runs)
            loss_wkts = criterion_wkts(pred_wkts, true_wkts)
            loss = loss_runs + 10.0 * loss_wkts
            
            num_nodes = batch.y.size(0)
            total_loss += loss.item() * num_nodes
            total_runs_mae += torch.abs(pred_runs - true_runs).sum().item()
            total_wkts_mae += torch.abs(pred_wkts - true_wkts).sum().item()
            total_nodes += num_nodes
            
    return total_loss / total_nodes, total_runs_mae / total_nodes, total_wkts_mae / total_nodes

def main():
    args = parse_args()
    device = torch.device(Config.DEVICE)
    print("=" * 70)
    print("  CRICENGINE AI — GRU + GATCN TRAINING PIPELINE")
    print("=" * 70)
    print(f"Device:           {device}")
    print(f"Competition:      {args.competition}")
    print(f"Epochs:           {args.epochs}")
    print(f"Batch Size:       {args.batch_size}")
    print(f"Learning Rate:    {args.lr}")
    print("=" * 70)
    
    # 1. Datasets & Loaders
    train_dataset = CricketMatchGraphDataset(competition=args.competition, split="train")
    val_dataset = CricketMatchGraphDataset(
        competition=args.competition,
        split="val",
        scaler_stats=train_dataset.scaler_stats
    )
    
    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=args.batch_size, shuffle=False)
    
    # 2. Model Initialization
    model = GRU_GATCN(
        input_dim=Config.INPUT_DIM,
        gru_hidden_dim=Config.GRU_HIDDEN_DIM,
        gru_num_layers=Config.GRU_NUM_LAYERS,
        gru_dropout=Config.GRU_DROPOUT,
        gat_hidden_dim=Config.GAT_HIDDEN_DIM,
        gat_heads=Config.GAT_HEADS,
        gat_dropout=Config.GAT_DROPOUT,
        output_dim=Config.OUTPUT_DIM
    ).to(device)
    
    # Total parameter count
    total_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"\nModel initialized successfully! Total Trainable Parameters: {total_params:,d}\n")
    
    # 3. Loss & Optimizer
    criterion_runs = nn.SmoothL1Loss()
    criterion_wkts = nn.SmoothL1Loss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=Config.WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=2)
    
    # 4. Training Loop
    history = {
        "train_loss": [], "val_loss": [],
        "train_runs_mae": [], "val_runs_mae": [],
        "train_wkts_mae": [], "val_wkts_mae": []
    }
    best_val_loss = float('inf')
    best_checkpoint_path = os.path.join(Config.CHECKPOINT_DIR, f"best_gru_gatcn_{args.competition.lower()}.pt")
    
    start_time = time.time()
    for epoch in range(1, args.epochs + 1):
        t_loss, t_runs_mae, t_wkts_mae = train_epoch(model, train_loader, optimizer, criterion_runs, criterion_wkts, device)
        v_loss, v_runs_mae, v_wkts_mae = evaluate(model, val_loader, criterion_runs, criterion_wkts, device)
        
        scheduler.step(v_loss)
        current_lr = optimizer.param_groups[0]['lr']
        
        history["train_loss"].append(t_loss)
        history["val_loss"].append(v_loss)
        history["train_runs_mae"].append(t_runs_mae)
        history["val_runs_mae"].append(v_runs_mae)
        history["train_wkts_mae"].append(t_wkts_mae)
        history["val_wkts_mae"].append(v_wkts_mae)
        
        print(f"Epoch [{epoch:02d}/{args.epochs:02d}] "
              f"Train Loss: {t_loss:.4f} | Val Loss: {v_loss:.4f} | "
              f"Runs MAE (Val): {v_runs_mae:.2f} | Wkts MAE (Val): {v_wkts_mae:.3f} | LR: {current_lr:.1e}")
        
        # Save best model checkpoint
        if v_loss < best_val_loss:
            best_val_loss = v_loss
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "best_val_loss": best_val_loss,
                "scaler_stats": train_dataset.scaler_stats,
                "config": {
                    "input_dim": Config.INPUT_DIM,
                    "gru_hidden_dim": Config.GRU_HIDDEN_DIM,
                    "gat_hidden_dim": Config.GAT_HIDDEN_DIM,
                    "gat_heads": Config.GAT_HEADS
                }
            }, best_checkpoint_path)
            print(f"  --> Checkpoint saved: {best_checkpoint_path} (Best Val Loss: {best_val_loss:.4f})")
            
    total_duration = time.time() - start_time
    print(f"\nTraining completed in {total_duration / 60:.2f} minutes.")
    
    # 5. Save History & Plot Curves
    metrics_path = os.path.join(Config.RESULTS_DIR, f"training_metrics_{args.competition.lower()}.json")
    with open(metrics_path, "w") as f:
        json.dump(history, f, indent=2)
    print(f"Saved training metrics to {metrics_path}")
    
    # Plotting Loss and MAE
    plt.figure(figsize=(12, 5))
    
    # Loss plot
    plt.subplot(1, 2, 1)
    plt.plot(range(1, args.epochs + 1), history["train_loss"], label="Train Loss", color="royalblue", lw=2)
    plt.plot(range(1, args.epochs + 1), history["val_loss"], label="Val Loss", color="crimson", lw=2)
    plt.title("Multi-Task Loss Curve", fontsize=12, fontweight="bold")
    plt.xlabel("Epoch")
    plt.ylabel("Smooth L1 Loss")
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.legend()
    
    # MAE plot
    plt.subplot(1, 2, 2)
    plt.plot(range(1, args.epochs + 1), history["val_runs_mae"], label="Batting Runs MAE", color="darkorange", lw=2)
    plt.plot(range(1, args.epochs + 1), [m * 10 for m in history["val_wkts_mae"]], label="Bowling Wickets MAE (x10)", color="forestgreen", lw=2)
    plt.title("Validation Error Curves", fontsize=12, fontweight="bold")
    plt.xlabel("Epoch")
    plt.ylabel("Mean Absolute Error")
    plt.grid(True, linestyle="--", alpha=0.6)
    plt.legend()
    
    plot_path = os.path.join(Config.RESULTS_DIR, f"training_curves_{args.competition.lower()}.png")
    plt.tight_layout()
    plt.savefig(plot_path, dpi=200)
    plt.close()
    print(f"Saved training curves to {plot_path}")
    print("\nGRU + GATCN MODEL TRAINING SUCCESSFULLY FINISHED!")

if __name__ == "__main__":
    main()
