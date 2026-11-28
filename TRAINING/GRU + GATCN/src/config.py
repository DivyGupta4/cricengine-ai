import os
import torch

class Config:
    # Hardware & Runtime
    DEVICE = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    SEED = 42

    # Data Settings
    DATA_DIR = "data"
    FEATURE_STORE_PATH = os.path.join(DATA_DIR, "feature_store_v3b")
    CANONICAL_DB_PATH = os.path.join(DATA_DIR, "curated", "cricengine.duckdb")
    TARGET_FORMAT = "T20"  # Focus on T20 (IPL + T20Is + Domestic SMAT)
    SEQUENCE_LENGTH = 5    # Last 5 matches form window per player
    MIN_PLAYER_MATCHES = 3 # Minimum matches for a player to be evaluated

    # Core numerical features extracted per match
    FEATURE_COLS = [
        "runs_scored",
        "balls_faced",
        "strike_rate",
        "boundary_pct",
        "dot_pct_faced",
        "overs_bowled",
        "runs_conceded",
        "wickets_credited",
        "economy_rate",
        "bowling_strike_rate",
        "catches_taken",
        "total_fielding_involvements",
        "batting_load",
        "bowling_load",
        "allrounder_balance_index",
        "player_age_at_match",
    ]
    INPUT_DIM = len(FEATURE_COLS)  # 16 features

    # GRU Temporal Form Encoder
    GRU_HIDDEN_DIM = 64
    GRU_NUM_LAYERS = 2
    GRU_DROPOUT = 0.2

    # GAT Match Interaction Layer
    GAT_HIDDEN_DIM = 64
    GAT_HEADS = 4
    GAT_DROPOUT = 0.2

    # Target Predictions (Multi-task output)
    # 1. Batting: Runs Scored
    # 2. Bowling: Wickets Credited
    TARGET_COLS = ["runs_scored", "wickets_credited"]
    OUTPUT_DIM = len(TARGET_COLS)

    # Training Settings
    BATCH_SIZE = 16       # 16 match graphs per batch
    LEARNING_RATE = 1e-3
    WEIGHT_DECAY = 1e-4
    EPOCHS = 15
    PATIENCE = 5          # Early stopping patience
    GRAD_CLIP = 1.0       # Gradient clipping

    # Output Directories
    CHECKPOINT_DIR = "checkpoints"
    RESULTS_DIR = "results"
