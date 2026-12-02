import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import GATConv


class BipartiteV6_GRU_GATCN(nn.Module):
    """
    Clean Modular Multi-Format Bipartite Spatio-Temporal GRU + GATCN (v6).
    Preserves the core GRU + opponent-only GATCN + linear prediction heads architecture,
    while supporting:
      - Variable historical sequence input_dim (15 baseline -> 42 full v6)
      - Pre-match context & 3 Bayesian rating pillars (context_dim >= 0) injected AFTER GRU, BEFORE GATCN
      - Optional role embedding (6 tactical roles) alongside format embedding (3 formats)
      - Optional directed pre-match H2H matchup edge attributes (edge_dim > 0) inside GATConv
      - Optional Kendall homoscedastic uncertainty weights for balanced multi-task optimization
    """

    def __init__(
        self,
        seq_input_dim: int,
        context_dim: int = 0,
        format_emb_dim: int = 32,
        role_emb_dim: int = 0,
        gru_hidden_dim: int = 128,
        gru_num_layers: int = 2,
        gru_dropout: float = 0.2,
        gat_hidden_dim: int = 128,
        gat_heads: int = 8,
        gat_dropout: float = 0.2,
        edge_dim: int = 0,
    ):
        super().__init__()
        self.format_emb = nn.Embedding(3, format_emb_dim)
        self.role_emb_dim = role_emb_dim
        self.role_emb = nn.Embedding(6, role_emb_dim) if role_emb_dim > 0 else None
        self.context_dim = context_dim
        self.edge_dim = edge_dim

        self.gru = nn.GRU(
            input_size=seq_input_dim + format_emb_dim,
            hidden_size=gru_hidden_dim,
            num_layers=gru_num_layers,
            batch_first=True,
            dropout=gru_dropout if gru_num_layers > 1 else 0.0,
        )
        self.gru_norm = nn.LayerNorm(gru_hidden_dim)

        pre_gat_dim = gru_hidden_dim + context_dim + role_emb_dim
        if context_dim > 0:
            self.ctx_norm = nn.LayerNorm(context_dim)
            self.ctx_proj = nn.Sequential(
                nn.Linear(context_dim, min(64, max(32, context_dim))),
                nn.ELU(),
                nn.Dropout(0.1),
            )
            pre_gat_dim = gru_hidden_dim + min(64, max(32, context_dim)) + role_emb_dim
        else:
            self.ctx_norm = None
            self.ctx_proj = None

        self.node_proj = nn.Sequential(
            nn.Linear(pre_gat_dim, gat_hidden_dim),
            nn.ELU(),
            nn.Dropout(gat_dropout),
        )

        # Edge-aware Bipartite GATConv (dataset includes explicit self-loops when edge_dim > 0)
        self.gat1 = GATConv(
            in_channels=gat_hidden_dim,
            out_channels=gat_hidden_dim // gat_heads,
            heads=gat_heads,
            concat=True,
            dropout=gat_dropout,
            add_self_loops=(edge_dim == 0),
            edge_dim=edge_dim if edge_dim > 0 else None,
        )
        self.gat1_norm = nn.LayerNorm(gat_hidden_dim)

        self.gat2 = GATConv(
            in_channels=gat_hidden_dim,
            out_channels=gat_hidden_dim,
            heads=1,
            concat=False,
            dropout=gat_dropout,
            add_self_loops=(edge_dim == 0),
            edge_dim=edge_dim if edge_dim > 0 else None,
        )
        self.gat2_norm = nn.LayerNorm(gat_hidden_dim)
        self.res_proj = nn.Linear(pre_gat_dim, gat_hidden_dim)

        # Unclipped Linear Heads (cleanly predict positive & negative standardized targets)
        self.rating_head = nn.Sequential(nn.Linear(gat_hidden_dim, 64), nn.ELU(), nn.Dropout(0.1), nn.Linear(64, 1))
        self.batting_head = nn.Sequential(nn.Linear(gat_hidden_dim, 64), nn.ELU(), nn.Dropout(0.1), nn.Linear(64, 1))
        self.bowling_head = nn.Sequential(nn.Linear(gat_hidden_dim, 64), nn.ELU(), nn.Dropout(0.1), nn.Linear(64, 1))

    def forward(self, x_seq, format_idx, edge_index, x_ctx=None, role_idx=None, edge_attr=None):
        N, T, _ = x_seq.shape
        if format_idx.dim() == 0:
            format_idx = format_idx.repeat(N)
        elif format_idx.size(0) != N:
            format_idx = format_idx.repeat_interleave(N // format_idx.size(0))

        f_emb = self.format_emb(format_idx)
        f_seq = f_emb.unsqueeze(1).expand(-1, T, -1)
        x_in = torch.cat([x_seq, f_seq], dim=-1)

        _, h_n = self.gru(x_in)
        h_temp = self.gru_norm(h_n[-1])

        parts = [h_temp]
        if self.ctx_proj is not None and x_ctx is not None:
            parts.append(self.ctx_proj(self.ctx_norm(x_ctx)))
        if self.role_emb is not None and role_idx is not None:
            parts.append(self.role_emb(role_idx))

        h_node = torch.cat(parts, dim=-1)
        x = self.node_proj(h_node)

        e_arg = edge_attr if (self.edge_dim > 0 and edge_attr is not None) else None
        h_g1 = F.elu(self.gat1_norm(self.gat1(x, edge_index, edge_attr=e_arg)))
        h_g2 = self.gat2_norm(self.gat2(h_g1, edge_index, edge_attr=e_arg))

        final_emb = F.elu(h_g2 + self.res_proj(h_node))
        rating = self.rating_head(final_emb).squeeze(-1)
        pred_runs = self.batting_head(final_emb).squeeze(-1)
        pred_wkts = self.bowling_head(final_emb).squeeze(-1)
        return rating, pred_runs, pred_wkts, final_emb

    def extract_synergy_matrix(self, embeddings, is_lhb, bowling_classes):
        """Post-training synergy S_ij (strictly isolated from training gradients)."""
        norm_emb = F.normalize(embeddings, p=2, dim=-1)
        S_neural = torch.mm(norm_emb, norm_emb.t())
        lhb = is_lhb.view(-1, 1)
        S_lr = (lhb != lhb.t()).float() * 0.5
        bc = torch.tensor(bowling_classes, device=embeddings.device) if not isinstance(bowling_classes, torch.Tensor) else bowling_classes
        is_pace = (bc == 1).float().view(-1, 1)
        is_spin = (bc == 2).float().view(-1, 1)
        S_bowl = (torch.mm(is_pace, is_spin.t()) + torch.mm(is_spin, is_pace.t())) * 0.5
        return S_neural + S_lr + S_bowl


class UncertaintyMultiTaskLoss(nn.Module):
    """Homoscedastic uncertainty weighting (Kendall et al.) for runs, wickets, and rating."""

    def __init__(self, base_loss="huber", huber_delta=1.0):
        super().__init__()
        self.log_vars = nn.Parameter(torch.zeros(3))
        self.criterion = nn.HuberLoss(delta=huber_delta) if base_loss == "huber" else nn.SmoothL1Loss()

    def forward(self, pr, tr, pw, tw, prat, trat):
        l_r = self.criterion(pr, tr)
        l_w = self.criterion(pw, tw)
        l_rat = self.criterion(prat, trat)
        total = (
            torch.exp(-self.log_vars[0]) * l_r + 0.5 * self.log_vars[0]
            + torch.exp(-self.log_vars[1]) * l_w + 0.5 * self.log_vars[1]
            + torch.exp(-self.log_vars[2]) * l_rat + 0.5 * self.log_vars[2]
        )
        return total, l_r, l_w, l_rat
