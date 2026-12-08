import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import TensorDataset, DataLoader
from torch_geometric.nn import SAGEConv, GATv2Conv, HeteroConv
from torch_geometric.data import HeteroData
import numpy as np
import os
import wandb  # <--- NEW IMPORT

# --- CONFIGURATION ---
DATASET_PATH = r"----ADD PATH_TO_YOUR_OFFLINE_DATASET_HERE----"
MODEL_SAVE_PATH = "wandb_pretrained_morl_gnn.pth"

# Model Config
NUM_APS = 4                 
NUM_AP_FEATURES = 12        
NUM_CLIENT_FEATURES = 0     
ACTION_PER_AP = 4           
HIDDEN_DIM = 64

# Training Config
BATCH_SIZE = 32
LR_ACTOR = 3e-4
LR_CRITIC = 1e-3
LR_ALPHA = 3e-4
EPOCHS = 100

# WandB Config
WANDB_PROJECT = "Arista-MORL-Offline"
WANDB_ENTITY = "----ADD YOUR WANDB ID---" 

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# --- MODEL (Same as before) ---
class HeteroGNNActorCritic(nn.Module):
    def __init__(self, num_aps, num_ap_features, num_client_features, action_dim_per_node):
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
        
        # Actor Head
        self.actor_head = nn.Sequential(
            nn.Linear(HIDDEN_DIM, 32), nn.ReLU(),
            nn.Linear(32, action_dim_per_node), nn.Tanh()
        )
        self.actor_std = nn.Parameter(torch.zeros(action_dim_per_node)) 

        # 3 Independent Critics
        self.critic_tput = nn.Sequential(nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1))
        self.critic_lat = nn.Sequential(nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1))
        self.critic_retry = nn.Sequential(nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1))

    def _unpack_observation_hetero(self, flat_obs):
        # ... (Paste your fixed _unpack_observation_hetero here) ...
        # Copied for completeness:
        batch_size = flat_obs.shape[0]
        split_idx = self.num_aps * self.num_ap_features
        feat_part = flat_obs[:, :split_idx]
        adj_part = flat_obs[:, split_idx:]
        
        ap_x = feat_part.reshape(batch_size * self.num_aps, self.num_ap_features)
        adj_mat = adj_part.reshape(batch_size, self.num_aps, self.num_aps)
        
        edges = torch.nonzero(adj_mat, as_tuple=False) 
        batch_indices, src_local, dst_local = edges[:, 0], edges[:, 1], edges[:, 2]
        src_global = (batch_indices * self.num_aps) + src_local
        dst_global = (batch_indices * self.num_aps) + dst_local
        edge_index_ap_ap = torch.stack([src_global, dst_global], dim=0)

        num_clients_per_ap = 2
        total_clients = batch_size * self.num_aps * num_clients_per_ap
        client_x = torch.randn((total_clients, 1), device=flat_obs.device) 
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
        x_dict = self.conv1(data.x_dict, data.edge_index_dict)
        x_dict['ap'] = F.elu(x_dict['ap'])
        x_dict = self.conv2(x_dict, data.edge_index_dict)
        ap_embeddings = self.norm(x_dict['ap'])
        ap_embeddings = F.elu(ap_embeddings)
        
        action_mean = self.actor_head(ap_embeddings)
        action_std = torch.exp(self.actor_std).expand_as(action_mean)
        
        v_tput = self.critic_tput(ap_embeddings)
        v_lat = self.critic_lat(ap_embeddings)
        v_retry = self.critic_retry(ap_embeddings)
        
        return action_mean, action_std, v_tput, v_lat, v_retry

# --- TRAINER ---
def train_offline():
    print(f"Using device: {device}")

    # 1. Initialize WandB
    wandb.init(project=WANDB_PROJECT, entity=WANDB_ENTITY, config={
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "lr_actor": LR_ACTOR,
        "model_type": "HeteroGNN_MORL",
    })

    if not os.path.exists(DATASET_PATH):
        print(f"Error: {DATASET_PATH} not found.")
        return

    # 2. Load Data
    data = torch.load(DATASET_PATH)
    dataset = TensorDataset(data['observations'], data['actions'], data['rewards_vec'])
    loader = DataLoader(dataset, batch_size=BATCH_SIZE, shuffle=True)
    print(f"Loaded {len(dataset)} samples.")

    # 3. Setup Model & Optimizers
    model = HeteroGNNActorCritic(NUM_APS, NUM_AP_FEATURES, NUM_CLIENT_FEATURES, ACTION_PER_AP).to(device)
    
    actor_optimizer = torch.optim.Adam(list(model.conv1.parameters()) + list(model.conv2.parameters()) + list(model.actor_head.parameters()), lr=LR_ACTOR)
    critic_optimizer = torch.optim.Adam(list(model.critic_tput.parameters()) + list(model.critic_lat.parameters()) + list(model.critic_retry.parameters()), lr=LR_CRITIC)

    # --- ALPHA (ENTROPY) SETUP ---
    # We learn alpha to balance exploration/exploitation automatically
    target_entropy = -ACTION_PER_AP # Heuristic: -dim(action)
    log_alpha = torch.zeros(1, requires_grad=True, device=device)
    alpha_optimizer = torch.optim.Adam([log_alpha], lr=LR_ALPHA)

    print("=== Starting Offline Training ===")
    model.train()

    for epoch in range(EPOCHS):
        total_bc = 0
        total_tput = 0
        total_lat = 0
        total_retry = 0
        total_alpha = 0
        total_entropy = 0
        
        for obs, true_actions, true_objectives in loader:
            obs = obs.to(device)
            true_actions = true_actions.to(device)
            true_objectives = true_objectives.to(device)

            # --- Forward Pass ---
            pred_mean, pred_std, pred_tput, pred_lat, pred_retry = model(obs)
            
            # --- 1. CRITIC UPDATE (Regression) ---
            targets_reshaped = true_objectives.reshape(obs.shape[0], NUM_APS, 3)
            target_tput = targets_reshaped[:, :, 0].reshape(-1, 1)
            target_lat  = targets_reshaped[:, :, 1].reshape(-1, 1)
            target_retry= targets_reshaped[:, :, 2].reshape(-1, 1)

            loss_tput = F.mse_loss(pred_tput.reshape(-1, 1), target_tput)
            loss_lat  = F.mse_loss(pred_lat.reshape(-1, 1), target_lat)
            loss_retry= F.mse_loss(pred_retry.reshape(-1, 1), target_retry)
            
            critic_loss = loss_tput + loss_lat + loss_retry
            
            critic_optimizer.zero_grad()
            critic_loss.backward(retain_graph=True) # Retain graph if sharing layers, but we separated optimizers so it's safer
            critic_optimizer.step()

            # --- 2. ACTOR UPDATE (BC + Entropy) ---
            # Re-run forward if needed, or detach critics. Here we use same graph.
            
            pred_action_flat = pred_mean.reshape(true_actions.shape)
            
            # Behavior Cloning Loss
            loss_bc = F.mse_loss(pred_action_flat, true_actions)
            
            # Actor Loss
            actor_loss = loss_bc 
            
            actor_optimizer.zero_grad()
            actor_loss.backward(retain_graph=True)
            actor_optimizer.step()

            # --- 3. ALPHA / ENTROPY UPDATE ---
            # Calculate current entropy of the policy
            # Reshape mean/std to [Batch*N, Actions]
            current_mean = pred_mean.reshape(-1, ACTION_PER_AP).detach() 
            current_std = pred_std.reshape(-1, ACTION_PER_AP).detach()
            dist = torch.distributions.Normal(current_mean, current_std)
            entropy = dist.entropy().sum(dim=-1).mean()

            # Alpha Loss: Minimize (alpha * (entropy - target_entropy))
            alpha = log_alpha.exp()
            alpha_loss = -(log_alpha * (entropy - target_entropy).detach())
            
            alpha_optimizer.zero_grad()
            alpha_loss.backward(retain_graph=True)
            alpha_optimizer.step()

            # --- LOGGING ACCUMULATION ---
            total_bc += loss_bc.item()
            total_tput += loss_tput.item()
            total_lat += loss_lat.item()
            total_retry += loss_retry.item()
            total_alpha += alpha_loss.item()
            total_entropy += entropy.item()

        # Calculate averages
        steps = len(loader)
        metrics = {
            "epoch": epoch,
            "loss/actor_bc": total_bc / steps,
            "loss/critic_tput": total_tput / steps,
            "loss/critic_lat": total_lat / steps,
            "loss/critic_retry": total_retry / steps,
            "loss/alpha": total_alpha / steps,
            "values/entropy": total_entropy / steps,
            "values/alpha": alpha.item()
        }

        # --- WANDB LOGGING ---
        wandb.log(metrics)

        if (epoch+1) % 10 == 0:
            print(f"Ep {epoch+1} | BC: {metrics['loss/actor_bc']:.4f} | Tput: {metrics['loss/critic_tput']:.4f} | Alpha: {metrics['values/alpha']:.3f}")

    torch.save(model.state_dict(), MODEL_SAVE_PATH)
    print(f"Saved to {MODEL_SAVE_PATH}")
    wandb.finish()

if __name__ == "__main__":
    train_offline()