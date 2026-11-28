import os
import torch

class Config:
    DEVICE = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    SEED = 42

    PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    DATA_DIR = os.path.join(PROJECT_ROOT, "data")
    FEATURE_STORE_PATH = os.path.join(DATA_DIR, "feature_store_v3b")
    CANONICAL_DB_PATH = os.path.join(DATA_DIR, "curated", "cricengine.duckdb")
    ENRICHMENT_PATH = os.path.join(DATA_DIR, "enrichment_v3b")

    SUPPORTED_FORMATS = ["Test", "ODI", "T20"]
    FORMAT_MAP = {"Test": 0, "ODI": 1, "T20": 2}
    SEQUENCE_LENGTH = 5

    FEATURE_COLS = [
        "runs_scored", "balls_faced", "strike_rate", "boundary_pct", "dot_pct_faced",
        "overs_bowled", "runs_conceded", "wickets_credited", "economy_rate", "bowling_strike_rate",
        "catches_taken", "total_fielding_involvements", "batting_load", "bowling_load",
        "allrounder_balance_index", "player_age_at_match",
    ]
    INPUT_DIM = len(FEATURE_COLS)

    # Scaled Architecture (~4x parameters vs Exp 3)
    FORMAT_EMB_DIM = 32
    GRU_HIDDEN_DIM = 128
    GRU_NUM_LAYERS = 2
    GRU_DROPOUT = 0.2

    GAT_HIDDEN_DIM = 128
    GAT_HEADS = 8
    GAT_DROPOUT = 0.2

    BATCH_SIZE = 32
    LEARNING_RATE = 8e-4
    WEIGHT_DECAY = 1e-4
    EPOCHS = 60
    PATIENCE = 12
    GRAD_CLIP = 1.0

    SYNERGY_WEIGHT = 0.35

    CHECKPOINT_DIR = os.path.join(os.path.dirname(__file__), "..", "checkpoints")
    RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")
