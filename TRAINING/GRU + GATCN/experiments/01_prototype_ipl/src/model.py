import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import GATConv, global_mean_pool

class GRU_GATCN(nn.Module):
    """
    GRU + GATCN: Spatio-Temporal Cricket Player Performance & Rating Model.
    
    1. Temporal Stage (GRU):
       Encodes each player's chronological sequence of past matches into a
       dynamic form vector capturing recent momentum, consistency, and decay.
       
    2. Spatial / Matchup Stage (GATCN):
       Constructs a match graph where nodes are players and edges represent
       teammate synergies and batter-bowler matchups. Graph Attention learns
       tactical weights dynamically based on player attributes.
       
    3. Multi-Task Output Head:
       Predicts expected runs scored and expected wickets taken in the match,
       while yielding latent player skill representations (Neural Elo).
    """
    def __init__(
        self,
        input_dim: int = 16,
        gru_hidden_dim: int = 64,
        gru_num_layers: int = 2,
        gru_dropout: float = 0.2,
        gat_hidden_dim: int = 64,
        gat_heads: int = 4,
        gat_dropout: float = 0.2,
        output_dim: int = 2
    ):
        super().__init__()
        
        # 1. Temporal Encoder (GRU)
        self.gru = nn.GRU(
            input_size=input_dim,
            hidden_size=gru_hidden_dim,
            num_layers=gru_num_layers,
            batch_first=True,
            dropout=gru_dropout if gru_num_layers > 1 else 0.0
        )
        self.gru_norm = nn.LayerNorm(gru_hidden_dim)
        
        # Linear projection from GRU hidden space to GAT input space
        self.node_proj = nn.Sequential(
            nn.Linear(gru_hidden_dim, gat_hidden_dim),
            nn.ReLU(),
            nn.Dropout(gat_dropout)
        )
        
        # 2. Spatial / Matchup Graph Attention (GATCN)
        # GATConv Layer 1 (Multi-head attention)
        self.gat1 = GATConv(
            in_channels=gat_hidden_dim,
            out_channels=gat_hidden_dim,
            heads=gat_heads,
            concat=True,
            dropout=gat_dropout
        )
        self.gat1_norm = nn.LayerNorm(gat_hidden_dim * gat_heads)
        
        # GATConv Layer 2 (Aggregates multi-head attention back to gat_hidden_dim)
        self.gat2 = GATConv(
            in_channels=gat_hidden_dim * gat_heads,
            out_channels=gat_hidden_dim,
            heads=1,
            concat=False,
            dropout=gat_dropout
        )
        self.gat2_norm = nn.LayerNorm(gat_hidden_dim)
        
        # Residual projection if dimensions differ
        self.res_proj = nn.Linear(gat_hidden_dim, gat_hidden_dim)
        
        # 3. Multi-Task Output Prediction Heads
        # Batting Head (Expected Runs)
        self.batting_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 32),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(32, 1),
            nn.Softplus() # Runs are non-negative
        )
        
        # Bowling Head (Expected Wickets)
        self.bowling_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 32),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(32, 1),
            nn.Softplus() # Wickets are non-negative
        )

    def forward(self, x_seq, edge_index, edge_attr=None):
        """
        Args:
            x_seq: [num_nodes, seq_len, input_dim] - Temporal past match history per player
            edge_index: [2, num_edges] - Graph connectivity (matchup + teammate links)
            edge_attr: Optional edge weights/features
        Returns:
            predictions: [num_nodes, 2] -> (expected_runs, expected_wickets)
            embeddings: [num_nodes, gat_hidden_dim] -> Latent player rating representations
        """
        # Step 1: GRU Temporal Form Encoding
        # x_seq shape: [N, T, D]
        gru_out, h_n = self.gru(x_seq)
        
        # Use the last hidden state of the top GRU layer: [N, gru_hidden_dim]
        # h_n shape: [num_layers, N, gru_hidden_dim]
        temporal_embedding = h_n[-1]
        temporal_embedding = self.gru_norm(temporal_embedding)
        
        # Project to GAT node feature space
        h = self.node_proj(temporal_embedding) # [N, gat_hidden_dim]
        h_res = self.res_proj(h)
        
        # Step 2: GATCN Spatial / Matchup Message Passing
        # GAT Layer 1
        h_gat1 = self.gat1(h, edge_index)
        h_gat1 = self.gat1_norm(h_gat1)
        h_gat1 = F.elu(h_gat1)
        
        # GAT Layer 2
        h_gat2 = self.gat2(h_gat1, edge_index)
        h_gat2 = self.gat2_norm(h_gat2 + h_res) # Residual skip connection
        embeddings = F.elu(h_gat2)              # [N, gat_hidden_dim]
        
        # Step 3: Multi-Task Predictions
        pred_runs = self.batting_head(embeddings)       # [N, 1]
        pred_wickets = self.bowling_head(embeddings)   # [N, 1]
        
        predictions = torch.cat([pred_runs, pred_wickets], dim=-1) # [N, 2]
        
        return predictions, embeddings
