import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import GATConv

class BipartiteScaled_GRU_GATCN(nn.Module):
    """
    Scaled Multi-Format Bipartite Spatio-Temporal GRU + GATCN (~400K+ parameters).

    Architectural Upgrades over Exp 3:
    1. True Bipartite Graph Structure:
       Edges strictly connect Team A <-> Team B (no teammate-to-teammate edges during GATCN),
       focusing message passing exclusively on opposing batter-vs-bowler confrontations.
    2. Increased Capacity:
       format_emb_dim=32, gru_hidden=128 (2 layers), gat_hidden=128, gat_heads=8.
    3. Unclipped Regression Heads (No Softplus):
       Since Z-scored runs/wickets are negative for low scores/0 wickets (e.g., -0.538),
       linear output layers avoid the +17.4 run / +0.64 wicket clipping floor.
    4. Directly Supervised rating_head:
       Trained against match impact (runs_z + wkts_z) alongside runs & wickets heads.
    """
    def __init__(
        self,
        input_dim: int = 16,
        format_emb_dim: int = 32,
        gru_hidden_dim: int = 128,
        gru_num_layers: int = 2,
        gru_dropout: float = 0.2,
        gat_hidden_dim: int = 128,
        gat_heads: int = 8,
        gat_dropout: float = 0.2
    ):
        super().__init__()
        self.format_emb = nn.Embedding(3, format_emb_dim)

        self.gru = nn.GRU(
            input_size=input_dim + format_emb_dim,
            hidden_size=gru_hidden_dim,
            num_layers=gru_num_layers,
            batch_first=True,
            dropout=gru_dropout if gru_num_layers > 1 else 0.0
        )
        self.gru_norm = nn.LayerNorm(gru_hidden_dim)

        self.node_proj = nn.Sequential(
            nn.Linear(gru_hidden_dim, gat_hidden_dim),
            nn.ELU(),
            nn.Dropout(gat_dropout)
        )

        # True Bipartite GATConv (add_self_loops=True preserves player's own node features)
        self.gat1 = GATConv(
            in_channels=gat_hidden_dim,
            out_channels=gat_hidden_dim // gat_heads,
            heads=gat_heads,
            concat=True,
            dropout=gat_dropout,
            add_self_loops=True
        )
        self.gat1_norm = nn.LayerNorm(gat_hidden_dim)

        self.gat2 = GATConv(
            in_channels=gat_hidden_dim,
            out_channels=gat_hidden_dim,
            heads=1,
            concat=False,
            dropout=gat_dropout,
            add_self_loops=True
        )
        self.gat2_norm = nn.LayerNorm(gat_hidden_dim)
        self.res_proj = nn.Linear(gru_hidden_dim, gat_hidden_dim)

        # Unclipped Output Heads (predict Z-scored targets cleanly across negative & positive range)
        self.rating_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 64),
            nn.ELU(),
            nn.Dropout(0.1),
            nn.Linear(64, 1)
        )
        self.batting_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 64),
            nn.ELU(),
            nn.Dropout(0.1),
            nn.Linear(64, 1)
        )
        self.bowling_head = nn.Sequential(
            nn.Linear(gat_hidden_dim, 64),
            nn.ELU(),
            nn.Dropout(0.1),
            nn.Linear(64, 1)
        )

    def forward(self, x_seq, format_idx, edge_index, return_attention=False):
        N, T, D = x_seq.shape
        if format_idx.dim() == 0:
            format_idx = format_idx.repeat(N)
        elif format_idx.size(0) != N:
            format_idx = format_idx.repeat_interleave(N // format_idx.size(0))

        f_emb = self.format_emb(format_idx)
        f_emb_expanded = f_emb.unsqueeze(1).expand(-1, T, -1)
        x_conditioned = torch.cat([x_seq, f_emb_expanded], dim=-1)

        _, h_n = self.gru(x_conditioned)
        temporal_emb = self.gru_norm(h_n[-1])
        h = self.node_proj(temporal_emb)
        h_res = self.res_proj(temporal_emb)

        if return_attention:
            h_gat1, (edge_idx_out, alpha1) = self.gat1(h, edge_index, return_attention_weights=True)
        else:
            h_gat1 = self.gat1(h, edge_index)

        h_gat1 = F.elu(self.gat1_norm(h_gat1 + h))
        h_gat2 = self.gat2(h_gat1, edge_index)
        embeddings = F.elu(self.gat2_norm(h_gat2 + h_res))

        ratings = self.rating_head(embeddings).squeeze(-1)
        pred_runs = self.batting_head(embeddings).squeeze(-1)
        pred_wkts = self.bowling_head(embeddings).squeeze(-1)

        if return_attention:
            return ratings, pred_runs, pred_wkts, embeddings, (edge_idx_out, alpha1)
        return ratings, pred_runs, pred_wkts, embeddings

    def extract_synergy_matrix(self, embeddings, lhb_mask, bowling_class_list):
        """Post-training synergy computation used ONLY in the final human-constrained MILP step."""
        norm_emb = F.normalize(embeddings, p=2, dim=-1)
        S_neural = torch.mm(norm_emb, norm_emb.t())

        lhb_tensor = lhb_mask.float().view(-1, 1)
        S_lr = (lhb_tensor != lhb_tensor.t()).float() * 0.5

        b_tensor = torch.tensor(bowling_class_list, device=embeddings.device).view(-1, 1)
        is_pace = (b_tensor == 1).float()
        is_spin = (b_tensor == 2).float()
        S_bowl = (torch.mm(is_pace, is_spin.t()) + torch.mm(is_spin, is_pace.t())) * 0.5

        S_ij = S_neural + S_lr + S_bowl
        S_ij.fill_diagonal_(0.0)
        return S_ij
