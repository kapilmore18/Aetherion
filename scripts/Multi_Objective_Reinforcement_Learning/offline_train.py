import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import TensorDataset, DataLoader
from torch_geometric.nn import SAGEConv, GATv2Conv, HeteroConv
from torch_geometric.data import HeteroData
import numpy as np
import os

# --- CONFIGURATION ---
DATASET_PATH = r"----ADD PATH_TO_YOUR_OFFLINE_DATASET_HERE----"
MODEL_SAVE_PATH = "real_pretrained_morl_gnncombined.pth"

# Model Hyperparameters
NUM_APS = 4                 # Must match your dataset generation
NUM_AP_FEATURES = 12        # 12 Features per AP (Config + Dynamic + Relative)
NUM_CLIENT_FEATURES = 0     # Simulated internally
ACTION_PER_AP = 4           # Power, Channel
HIDDEN_DIM = 64

NUM_CLIENTS_PER_AP = 5
BATCH_SIZE = 64
LR = 3e-4
EPOCHS = 100

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

class HeteroGNNActorCritic(nn.Module):
    def __init__(self, num_aps, num_ap_features, num_client_features=5, action_dim_per_node=4):
        super().__init__()
        self.num_aps = num_aps
        self.num_ap_features = num_ap_features

        self.conv1 = HeteroConv({
            ('client', 'connects', 'ap'): SAGEConv((-1, -1), HIDDEN_DIM),
            ('ap', 'interferes', 'ap'): GATv2Conv((-1, -1), HIDDEN_DIM, heads=2, concat=False, add_self_loops=False)
        }, aggr='sum')

        self.conv2 = HeteroConv({
            ('ap', 'interferes', 'ap'): GATv2Conv(HIDDEN_DIM, HIDDEN_DIM, heads=1, add_self_loops=False)
        }, aggr='sum')

        self.norm = nn.LayerNorm(HIDDEN_DIM)
        
        self.actor_head = nn.Sequential(
            nn.Linear(HIDDEN_DIM, 32),
            nn.ReLU(),
            nn.Linear(32, action_dim_per_node),
            nn.Tanh() # Action range [-1, 1]
        )
        self.actor_std = nn.Parameter(torch.zeros(action_dim_per_node)) 

        # 1. Throughput Critic (Performance)
        self.critic_tput = nn.Sequential(
            nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1)
        )
        # 2. Latency Critic (Quality)
        self.critic_lat = nn.Sequential(
            nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1)
        )
        # 3. Retry Critic (Safety/Cost)
        self.critic_retry = nn.Sequential(
            nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1)
        )

    def _unpack_observation_hetero(self, flat_obs):
        """
        Parses the flat observation vector which contains:
        [Features (N*12) | Adjacency (N*N)]
        """
        batch_size = flat_obs.shape[0]
        
        # 1. Split Features and Adjacency
        # Expected size: N * F (features) + N * N (adjacency)
        split_idx = self.num_aps * self.num_ap_features
        
        feat_part = flat_obs[:, :split_idx]
        adj_part = flat_obs[:, split_idx:]
        
        ap_x = feat_part.reshape(batch_size * self.num_aps, self.num_ap_features)
        adj_mat = adj_part.reshape(batch_size, self.num_aps, self.num_aps)
        edges = torch.nonzero(adj_mat, as_tuple=False) 
        
        batch_indices = edges[:, 0]
        src_local = edges[:, 1]
        dst_local = edges[:, 2]
        
        src_global = (batch_indices * self.num_aps) + src_local
        dst_global = (batch_indices * self.num_aps) + dst_local
        
        edge_index_ap_ap = torch.stack([src_global, dst_global], dim=0)

        num_clients_per_ap = 5
        total_clients = batch_size * self.num_aps * num_clients_per_ap
        client_x = torch.randn((total_clients, 1), device=flat_obs.device) # Dummy feat

        client_indices = torch.arange(total_clients, device=flat_obs.device)
        ap_indices_for_clients = torch.arange(batch_size * self.num_aps, device=flat_obs.device).repeat_interleave(num_clients_per_ap)
        edge_index_client_ap = torch.stack([client_indices, ap_indices_for_clients], dim=0)

        data = HeteroData()
        data['ap'].x = ap_x
        data['client'].x = client_x
        data['client', 'connects', 'ap'].edge_index = edge_index_client_ap
        data['ap', 'interferes', 'ap'].edge_index = edge_index_ap_ap
        return data
    
    def forward(self, flat_obs):
        data = self._unpack_observation_hetero(flat_obs)
        x_dict = data.x_dict
        edge_index_dict = data.edge_index_dict
        
        x_dict = self.conv1(x_dict, edge_index_dict)
        x_dict['ap'] = F.elu(x_dict['ap'])
        
        x_dict = self.conv2(x_dict, edge_index_dict)
        ap_embeddings = self.norm(x_dict['ap'])
        ap_embeddings = F.elu(ap_embeddings)
        
        # Heads
        action_mean = self.actor_head(ap_embeddings)
        action_std = torch.exp(self.actor_std).expand_as(action_mean)
        
        # 3. Multi-Objective Critic Outputs
        v_tput = self.critic_tput(ap_embeddings)
        v_lat = self.critic_lat(ap_embeddings)
        v_retry = self.critic_retry(ap_embeddings)
        
        return action_mean, action_std, v_tput, v_lat, v_retry

# --- 2. TRAINING LOOP ---
def train_offline():
    print(f"Using device: {device}")

    if not os.path.exists(DATASET_PATH):
        print(f"Error: {DATASET_PATH} not found. Run your dataset processing script first.")
        return

    print("Loading Offline MORL Dataset...")
    data = torch.load(DATASET_PATH)
    
    dataset = TensorDataset(
        data['observations'], 
        data['actions'], 
        data['rewards_vec'], 
    )
    loader = DataLoader(dataset, batch_size=BATCH_SIZE, shuffle=True)
    print(f"Loaded {len(dataset)} samples.")

    model = HeteroGNNActorCritic(NUM_APS, NUM_AP_FEATURES, NUM_CLIENT_FEATURES, ACTION_PER_AP).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)

    print("=== Starting Offline Training ===")
    model.train()

    for epoch in range(EPOCHS):
        total_bc_loss = 0
        total_r_loss = 0
        total_c_loss = 0
        
        for obs, true_actions, target_r in loader:
            obs = obs.to(device)
            true_actions = true_actions.to(device)
            target_r = target_r.to(device) # Shape: [Batch, Num_APs * 3]

            pred_action_mean, _, pred_tput, pred_lat, pred_retry = model(obs)

            targets_reshaped = target_r.reshape(obs.shape[0], NUM_APS, 3)
            
            target_tput_flat  = targets_reshaped[:, :, 0].reshape(-1, 1)
            target_lat_flat   = targets_reshaped[:, :, 1].reshape(-1, 1)
            target_retry_flat = targets_reshaped[:, :, 2].reshape(-1, 1)

            pred_action_flat = pred_action_mean.reshape(true_actions.shape)
            
            pred_tput_flat = pred_tput.reshape(-1, 1)
            pred_lat_flat  = pred_lat.reshape(-1, 1)
            pred_retry_flat = pred_retry.reshape(-1, 1)

            loss_bc = F.mse_loss(pred_action_flat, true_actions)

            loss_tput  = F.mse_loss(pred_tput_flat, target_tput_flat)
            loss_lat   = F.mse_loss(pred_lat_flat, target_lat_flat)
            loss_retry = F.mse_loss(pred_retry_flat, target_retry_flat)
            
            total_loss = loss_bc + loss_tput + loss_lat + loss_retry
            
            optimizer.zero_grad()
            total_loss.backward()
            optimizer.step()
            
            total_bc_loss += loss_bc.item()
            total_r_loss += (loss_tput.item() + loss_lat.item()) 
            total_c_loss += loss_retry.item() # Grouping cost metrics
        
            avg_bc_loss = total_bc_loss / len(loader)
            avg_r_loss = total_r_loss / len(loader)
            avg_c_loss = total_c_loss / len(loader)

        print(f"Epoch [{epoch+1}/{EPOCHS}] - BC Loss: {avg_bc_loss:.4f}, Reward Loss: {avg_r_loss:.4f}, Cost Loss: {avg_c_loss:.4f}")

    # Save
    torch.save(model.state_dict(), MODEL_SAVE_PATH)
    print(f"Training Complete. Model saved to {MODEL_SAVE_PATH}")

if __name__ == "__main__":
    train_offline()