import os
import duckdb
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset
from torch_geometric.data import Data
from tqdm import tqdm
from src.config import Config

class CricketMatchGraphDataset(Dataset):
    """
    Constructs Spatio-Temporal Match Graphs from the CricEngine feature store:
    
    - Node attributes: Temporal sequence of each player's past L matches (x_seq)
    - Edge indices: Complete bipartite inter-team connections (opponents) +
                    clique intra-team connections (teammates) + self-loops
    - Node targets: Realized (runs_scored, wickets_credited) in that match
    """
    def __init__(
        self,
        competition: str = "all", # 'IPL', 'T20I', 'SMAT', or 'all'
        sequence_length: int = 5,
        split: str = "train",     # 'train' (< 2023), 'val' (2023-2024), 'test' (>= 2024)
        scaler_stats: dict = None,
        max_matches: int = None
    ):
        super().__init__()
        self.seq_len = sequence_length
        self.split = split
        self.feature_cols = Config.FEATURE_COLS
        self.target_cols = Config.TARGET_COLS
        
        # 1. Load data via DuckDB
        con = duckdb.connect()
        query = f"""
            SELECT 
                player_id,
                match_id,
                competition_name,
                competition_tier,
                start_date,
                team_name,
                opposition_team,
                {", ".join(self.feature_cols)},
                runs_scored,
                wickets_credited
            FROM read_parquet('{Config.FEATURE_STORE_PATH}/player_match/match_format=T20/**/*.parquet')
            WHERE in_starting_xi = TRUE
        """
        if competition == "IPL":
            query += " AND competition_name = 'Indian Premier League'"
        elif competition == "T20I":
            query += " AND competition_name = 'T20 Internationals'"
        elif competition == "SMAT":
            query += " AND competition_name = 'Syed Mushtaq Ali Trophy'"
            
        query += " ORDER BY start_date ASC, match_id ASC"
        
        print(f"Loading data for {competition} ({split} split)...")
        df = con.execute(query).df()
        con.close()
        
        # Clean null values
        for col in self.feature_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0.0).astype(np.float32)
        df['runs_scored'] = pd.to_numeric(df['runs_scored'], errors='coerce').fillna(0.0).astype(np.float32)
        df['wickets_credited'] = pd.to_numeric(df['wickets_credited'], errors='coerce').fillna(0.0).astype(np.float32)
        
        # 2. Compute or apply normalization
        if scaler_stats is None:
            # Training split computes scaler
            self.scaler_mean = df[self.feature_cols].mean().values.astype(np.float32)
            self.scaler_std = df[self.feature_cols].std().replace(0, 1.0).values.astype(np.float32)
        else:
            self.scaler_mean = scaler_stats['mean']
            self.scaler_std = scaler_stats['std']
            
        self.scaler_stats = {'mean': self.scaler_mean, 'std': self.scaler_std}
        
        # Normalize features
        norm_features = (df[self.feature_cols].values - self.scaler_mean) / self.scaler_std
        for i, col in enumerate(self.feature_cols):
            df[col] = norm_features[:, i]
            
        # 3. Chronological Train / Val / Test split
        df['year'] = pd.to_datetime(df['start_date']).dt.year
        if split == "train":
            match_mask = df['year'] < 2023
        elif split == "val":
            match_mask = (df['year'] >= 2023) & (df['year'] < 2024)
        elif split == "test":
            match_mask = df['year'] >= 2024
        else:
            match_mask = pd.Series([True] * len(df))
            
        # 4. Build Player Temporal History Cache
        print(f"Indexing chronological player history across {df['match_id'].nunique()} matches...")
        player_histories = {} # player_id -> list of feature arrays
        match_graphs = []
        
        # Group by match
        grouped = df.groupby('match_id', sort=False)
        match_ids = df['match_id'].unique()
        
        if max_matches:
            match_ids = match_ids[:max_matches]
            
        for match_id in tqdm(match_ids, desc=f"Constructing {split} graphs"):
            m_df = grouped.get_group(match_id)
            is_in_split = match_mask[m_df.index[0]]
            
            # Extract match members (typically 22 players)
            num_players = len(m_df)
            if num_players < 14: # Ignore abnormal truncated scorecard matches
                continue
                
            p_features = m_df[self.feature_cols].values
            p_targets = m_df[['runs_scored', 'wickets_credited']].values
            p_teams = m_df['team_name'].values
            p_ids = m_df['player_id'].values
            
            # Construct temporal sequences for each player in this match
            match_x_seq = []
            for i, pid in enumerate(p_ids):
                hist = player_histories.get(pid, [])
                if len(hist) == 0:
                    # Debut / No prior history: pad with zeros (representing average normalized form)
                    seq = np.zeros((self.seq_len, len(self.feature_cols)), dtype=np.float32)
                elif len(hist) < self.seq_len:
                    # Partial history: pad front with zeros
                    pad = np.zeros((self.seq_len - len(hist), len(self.feature_cols)), dtype=np.float32)
                    seq = np.vstack([pad, hist])
                else:
                    seq = np.array(hist[-self.seq_len:], dtype=np.float32)
                    
                match_x_seq.append(seq)
                
                # Update history with this match for FUTURE matches
                if pid not in player_histories:
                    player_histories[pid] = []
                player_histories[pid].append(p_features[i])
                
            # Only save graph if this match belongs to the requested split
            if is_in_split:
                match_x_seq = np.array(match_x_seq, dtype=np.float32)
                
                # Construct Edge Index (Match graph topology)
                # Edges: All pairs of players within the match (Teammates + Opponents + Self-loops)
                # Shape: [2, num_players * num_players]
                src = np.repeat(np.arange(num_players), num_players)
                dst = np.tile(np.arange(num_players), num_players)
                edge_index = torch.tensor(np.stack([src, dst]), dtype=torch.long)
                
                graph_data = Data(
                    x_seq=torch.tensor(match_x_seq, dtype=torch.float32),
                    edge_index=edge_index,
                    y=torch.tensor(p_targets, dtype=torch.float32),
                    num_nodes=num_players,
                    match_id=match_id
                )
                match_graphs.append(graph_data)
                
        self.graphs = match_graphs
        print(f"Constructed {len(self.graphs)} match graphs for {split} split.")

    def __len__(self):
        return len(self.graphs)

    def __getitem__(self, idx):
        return self.graphs[idx]
