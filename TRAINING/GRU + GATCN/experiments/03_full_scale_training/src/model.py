import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import GATConv

class MultiFormat_GRU_GATCN(nn.Module):
    """
    Multi-Format Spatio-Temporal Player Rating & Synergy Engine.
    
    1. Format Conditioned GRU:
       Embeds the match format (Test, ODI, T20) per node so that temporal momentum
       is properly calibrated to match dynamics.
       
    2. GATCN Interaction & Synergy Extractor:
       Calculates matchup weights between players and outputs:
       a) Latent Player Rating vector R_i for the fixture.
       b) Pairwise Synergy Matrix S_ij derived from cross-attention weights.
       
    3. Multi-Task Output Head:
       Maps latent representations to Expected Runs, Wickets, and Composite Rating.
    """
    def __init__(
        self,
        input_dim: int = 16,
        format_emb_dim: int = 16,
        gru_hidden_dim: int = 64,
        gru_num_layers: int = 2,
        gru_dropout: float = 0.2,
        gat_hidden_dim: int = 64,
        gat_heads: int = 4,
        gat_dropout: float = 0.2
    ):
        super().__init__()
        
        # Format Embedding (0: Test, 1: ODI, 2: T20)
        self.format_emb = nn.Embedding(3, format_emb_dim)
        
        # 1. Temporal GRU
        self.gru = nn.GRU(
            input_size=input_dim + format_emb_dim,
            hidden_size=gru_hidden_dim,
            num_layers=gru_num_layers,
            batch_first=True,
            dropout=gru_dropout if gru_num_layers > 1 else 0.0
        )
        self.gru_norm = nn.LayerNorm(gru_hidden_dim)
        
        # Projection to GAT node space
        self.node_proj = nn.Sequential(
            nn.Linear(gru_hidden_dim, gat_hidden_dim),
            nn.ReLU(),
            nn.Dropout(gat_dropout)
        )
        
        # 2. Graph Attention Network (GATCN)
        self.gat1 = GATConv(
            in_channels=gat_hidden_dim,
            out_channels=gat_hidden_dim,
            heads=gat_heads,
            concat=True,
            dropout=gat_dropout
        )
        self.gat1_norm = nn.LayerNorm(gat_hidden_dim * gat_heads)
        
        self.gat2 = GATConv(
            in_channels=gat_hidden_dim * gat_heads,
            out_channels=gat_hidden_dim,
            heads=1,
            concat=False,
            dropout=gat_dropout
        )
        self.gat2_norm = nn.LayerNorm(gat_hidden_dim)
        self.res_proj = nn.Linear(gat_hidden_dim, gat_hidden_dim)
        
        # 3. Output Heads
        # Rating Head: Scalar rating score
        self.rating_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Softplus()
        )
        
        # Batting Head (Expected Runs)
        self.batting_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Softplus()
        )
        
        # Bowling Head (Expected Wickets)
        self.bowling_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Softplus()
        )

    def forward(self, x_seq, format_idx, edge_index, return_attention=False):
        """
        Args:
            x_seq: [N, T, D] - Trailing L-match history
            format_idx: [N] - Format index per player node (0: Test, 1: ODI, 2: T20)
            edge_index: [2, E] - Graph connections
            return_attention: bool - Whether to extract pairwise synergy matrix
        """
        N, T, D = x_seq.shape
        
        # Ensure format_idx is 1D tensor of shape [N]
        if format_idx.dim() == 0:
            format_idx = format_idx.repeat(N)
        elif format_idx.size(0) != N:
            format_idx = format_idx.repeat_interleave(N // format_idx.size(0))
            
        f_emb = self.format_emb(format_idx) # [N, format_emb_dim]
        f_emb_expanded = f_emb.unsqueeze(1).expand(-1, T, -1) # [N, T, format_emb_dim]
        x_conditioned = torch.cat([x_seq, f_emb_expanded], dim=-1) # [N, T, D + format_emb_dim]
        
        # 1. Temporal Encoding (GRU)
        gru_out, h_n = self.gru(x_conditioned)
        temporal_emb = self.gru_norm(h_n[-1]) # [N, gru_hidden_dim]
        h = self.node_proj(temporal_emb)      # [N, gat_hidden_dim]
        h_res = self.res_proj(h)
        
        # 2. Graph Attention Message Passing
        if return_attention:
            h_gat1, (edge_idx_out, alpha1) = self.gat1(h, edge_index, return_attention_weights=True)
        else:
            h_gat1 = self.gat1(h, edge_index)
            
        h_gat1 = self.gat1_norm(h_gat1)
        h_gat1 = F.elu(h_gat1)
        
        h_gat2 = self.gat2(h_gat1, edge_index)
        h_gat2 = self.gat2_norm(h_gat2 + h_res)
        embeddings = F.elu(h_gat2) # [N, gat_hidden_dim]
        
        # 3. Output Predictions
        ratings = self.rating_head(embeddings).squeeze(-1) # [N] (Neural Elo Rating)
        pred_runs = self.batting_head(embeddings).squeeze(-1)
        pred_wkts = self.bowling_head(embeddings).squeeze(-1)
        
        if return_attention:
            return ratings, pred_runs, pred_wkts, embeddings, (edge_idx_out, alpha1)
        return ratings, pred_runs, pred_wkts, embeddings

    def extract_synergy_matrix(self, embeddings, lhb_mask, bowling_class_list):
        """
        Computes the complete Pairwise Synergy Matrix S_ij for a candidate pool:
        S_ij = S_neural (GAT cosine affinity) 
             + S_LR (Left-Right combination bonus for adjacent pairs)
             + S_Bowl (Complementary bowling styles: Pace + Spin pairing)
        """
        N = embeddings.size(0)
        norm_emb = F.normalize(embeddings, p=2, dim=-1)
        
        # Neural Cosine Synergy: [N, N]
        S_neural = torch.mm(norm_emb, norm_emb.t())
        
        # Tactical Left-Right Batting Synergy: Opposing handedness receives bonus
        lhb_tensor = lhb_mask.float().view(-1, 1)
        S_lr = (lhb_tensor != lhb_tensor.t()).float() * 0.5
        
        # Complementary Bowling Synergy: Pairing Pace with Spin
        b_tensor = torch.tensor(bowling_class_list, device=embeddings.device).view(-1, 1)
        is_pace = (b_tensor == 1).float()
        is_spin = (b_tensor == 2).float()
        S_bowl = (torch.mm(is_pace, is_spin.t()) + torch.mm(is_spin, is_pace.t())) * 0.5
        
        # Composite Synergy Matrix S_ij
        S_ij = S_neural + S_lr + S_bowl
        S_ij.fill_diagonal_(0.0)
        
        return S_ij
