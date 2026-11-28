import os
import torch

class Config:
    # Hardware & Runtime
    DEVICE = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    SEED = 42

    # Data Paths
    PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    DATA_DIR = os.path.join(PROJECT_ROOT, "data")
    FEATURE_STORE_PATH = os.path.join(DATA_DIR, "feature_store_v3b")
    CANONICAL_DB_PATH = os.path.join(DATA_DIR, "curated", "cricengine.duckdb")
    ENRICHMENT_PATH = os.path.join(DATA_DIR, "enrichment_v3b")

    # Formats
    SUPPORTED_FORMATS = ["Test", "ODI", "T20"]
    FORMAT_MAP = {"Test": 0, "ODI": 1, "T20": 2}

    # Sequence Length for Player Form Tracking
    SEQUENCE_LENGTH = 5

    # Core Numerical Features (16 features)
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
    INPUT_DIM = len(FEATURE_COLS)

    # GRU + GATCN Architecture
    GRU_HIDDEN_DIM = 64
    GRU_NUM_LAYERS = 2
    GRU_DROPOUT = 0.2

    GAT_HIDDEN_DIM = 64
    GAT_HEADS = 4
    GAT_DROPOUT = 0.2

    OUTPUT_DIM = 2 # (Expected Runs, Expected Wickets)

    # Training Hyperparameters
    BATCH_SIZE = 32
    LEARNING_RATE = 1e-3
    WEIGHT_DECAY = 1e-4
    EPOCHS = 100
    PATIENCE = 15
    GRAD_CLIP = 1.0

    # Optimization Constraints
    TARGET_XI_SIZE = 11
    MIN_WICKETKEEPERS = 1
    MIN_BOWLERS = 5
    SYNERGY_WEIGHT = 0.35

    # Checkpoint & Output Directories
    EXP3_CHECKPOINT = os.path.join(PROJECT_ROOT, "experiments", "03_full_scale_training", "checkpoints", "best_gru_gatcn_100epochs.pt")
    CHECKPOINT_DIR = os.path.join(os.path.dirname(__file__), "..", "checkpoints")
    RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
