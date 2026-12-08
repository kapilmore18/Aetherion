import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv, GATv2Conv, HeteroConv, Linear
from torch_geometric.data import HeteroData, Batch
import os
import wandb # <--- WandB Import

from netsim_env_v2 import NetSimGlobalEnv

# --- 1. CONFIGURATION ---  
NUM_APS = 4 
NUM_AP_FEATURES = 12      
NUM_CLIENT_FEATURES = 0   
ACTION_PER_AP = 4         

HIDDEN_DIM = 64
LR_ACTOR = 3e-4
LR_CRITIC = 1e-3
GAMMA = 0.99
CLIP_EPS = 0.2
COST_LIMIT = 0.5     
LAMBDA_LR = 0.05     

# Preference Weights
W_TPUT = 1.0
W_LAT = 0.5
W_RETRY = 0.5

# WandB Config
WANDB_PROJECT = "---ADD YOUR PROJECT NAME HERE---"
WANDB_ENTITY = "--ADD YOUR WANDB ID--"  # Updated based on your previous logs

# NetSim Paths
CONFIG_PATH = r"---ADD YOUR CONFIG PATH HERE---"
IOPATH      = r"---ADD YOUR I/O PATH HERE---"
APP_PATH    = r"---ADD YOUR APPLICATION PATH HERE---"
LICENSE_PATH= r"---ADD YOUR LICENSE PATH HERE---"

# --- 2. MULTI-OBJECTIVE GNN POLICY ---
class HeteroGNNActorCritic(nn.Module):
    def __init__(self, num_aps, num_ap_features, num_client_features, action_dim_per_node):
        super().__init__()
        self.num_aps = num_aps
        self.num_ap_features = num_ap_features
        
        # --- GNN Layers ---
        self.conv1 = HeteroConv({
            ('client', 'connects', 'ap'): SAGEConv((-1, -1), HIDDEN_DIM),
            ('ap', 'interferes', 'ap'): GATv2Conv((-1, -1), HIDDEN_DIM, heads=2, concat=False, add_self_loops=False)
        }, aggr='sum')

        self.conv2 = HeteroConv({
            ('ap', 'interferes', 'ap'): GATv2Conv(HIDDEN_DIM, HIDDEN_DIM, heads=1, add_self_loops=False)
        }, aggr='sum')

        self.norm = nn.LayerNorm(HIDDEN_DIM)
        
        # --- Actor Head ---
        self.actor_head = nn.Sequential(
            nn.Linear(HIDDEN_DIM, 32),
            nn.ReLU(),
            nn.Linear(32, action_dim_per_node),
            nn.Tanh()
        )
        self.actor_std = nn.Parameter(torch.zeros(action_dim_per_node)) 

        # --- 3 Independent Critics ---
        self.critic_tput = nn.Sequential(nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1))
        self.critic_lat = nn.Sequential(nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1))
        self.critic_retry = nn.Sequential(nn.Linear(HIDDEN_DIM, 32), nn.ELU(), nn.Linear(32, 1))

    def _unpack_observation_hetero(self, flat_obs):
        device = flat_obs.device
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

        num_clients_per_ap = 2 # Dummy clients
        total_clients = batch_size * self.num_aps * num_clients_per_ap
        client_x = torch.randn((total_clients, 1), device=device) 
        client_idx = torch.arange(total_clients, device=device)
        ap_idx_for_clients = torch.arange(batch_size * self.num_aps, device=device).repeat_interleave(num_clients_per_ap)
        edge_index_client_ap = torch.stack([client_idx, ap_idx_for_clients], dim=0)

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

# --- 3. TRAINER ---
def train():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    
    # Init WandB
    wandb.init(project=WANDB_PROJECT, entity=WANDB_ENTITY, config={
        "w_tput": W_TPUT,
        "w_lat": W_LAT,
        "w_retry": W_RETRY,
        "cost_limit": COST_LIMIT,
        "gamma": GAMMA,
        "lr_actor": LR_ACTOR
    })
    
    env = NetSimGlobalEnv(CONFIG_PATH, APP_PATH, IOPATH, LICENSE_PATH)
    model = HeteroGNNActorCritic(NUM_APS, NUM_AP_FEATURES, NUM_CLIENT_FEATURES, ACTION_PER_AP).to(device)
    
    # --- LOAD PRE-TRAINED WEIGHTS ---
    pretrained_path = r"offline_morl_weights.pth"
    if os.path.exists(pretrained_path):
        print(f"Loading Offline MORL Weights from {pretrained_path}...")
        model.load_state_dict(torch.load(pretrained_path))
    else:
        print("Starting from scratch (No offline weights found).")
    # --------------------------------

    optimizer = torch.optim.Adam(model.parameters(), lr=LR_ACTOR)
    log_lagrange_lambda = torch.tensor(np.log(0.01), requires_grad=True, device=device)
    optimizer_lambda = torch.optim.Adam([log_lagrange_lambda], lr=LAMBDA_LR)

    print("[Env] === Starting Online MORL Training ===")
    
    for episode in range(200): 
        obs, _ = env.reset()
        obs = torch.tensor(obs, dtype=torch.float32).unsqueeze(0).to(device)
        
        log_probs, actions, states = [], [], []
        vals_tput, vals_lat, vals_retry = [], [], []
        rews_tput, rews_lat, rews_retry = [], [], []
        
        total_ep_reward = 0
        total_ep_cost = 0
        
        for step in range(50): 
            with torch.no_grad():
                mean, std, v_t, v_l, v_r = model(obs)
                mean = mean.reshape(1, -1)
                std = std.reshape(1, -1)
                dist = torch.distributions.Normal(mean, std)
                action = dist.sample()
                action_log_prob = dist.log_prob(action).sum()

            next_obs, _, terminated, info = env.step(action.cpu().numpy().flatten())
            
            raw_obj = np.array(info.get('rewards_vec', np.zeros(NUM_APS*3)))
            obj_matrix = raw_obj.reshape(NUM_APS, 3)
            r_tput, r_lat, r_retry = obj_matrix[:, 0], obj_matrix[:, 1], obj_matrix[:, 2]

            states.append(obs)
            actions.append(action)
            log_probs.append(action_log_prob)
            
            vals_tput.append(v_t.T)
            vals_lat.append(v_l.T)
            vals_retry.append(v_r.T)
            
            rews_tput.append(torch.tensor(r_tput, dtype=torch.float32).to(device))
            rews_lat.append(torch.tensor(r_lat, dtype=torch.float32).to(device))
            rews_retry.append(torch.tensor(r_retry, dtype=torch.float32).to(device))
            
            obs = torch.tensor(next_obs, dtype=torch.float32).unsqueeze(0).to(device)
            total_ep_reward += np.sum(r_tput)
            total_ep_cost += np.sum(r_retry)
            
            wandb.log({
                "step_tput": np.sum(r_tput),
                "step_latency": np.sum(r_lat),
                "step_retry": np.sum(r_retry) # If you calculated it for gym compatibility
            })

            if terminated: break
        
        def compute_returns(rewards_list):
            ret = []
            R = torch.zeros(NUM_APS).to(device)
            for r in reversed(rewards_list):
                R = r + GAMMA * R
                ret.insert(0, R)
            return torch.stack(ret)

        returns_tput = compute_returns(rews_tput)
        returns_lat  = compute_returns(rews_lat)
        returns_retry= compute_returns(rews_retry)
        
        old_log_probs = torch.stack(log_probs).detach()
        states_tensor = torch.cat(states)
        actions_tensor = torch.cat(actions)

        # --- PPO UPDATE ---
        loss_tracker = {'actor': 0, 'critic': 0, 'safety': 0}
        
        for _ in range(5):
            mean, std, pred_tput, pred_lat, pred_retry = model(states_tensor)
            
            pred_tput = pred_tput.reshape(-1, NUM_APS)
            pred_lat  = pred_lat.reshape(-1, NUM_APS)
            pred_retry= pred_retry.reshape(-1, NUM_APS)

            mean_flat = mean.reshape(actions_tensor.shape[0], -1)
            std_flat = std.reshape(actions_tensor.shape[0], -1)
            dist = torch.distributions.Normal(mean_flat, std_flat)
            new_log_probs = dist.log_prob(actions_tensor).sum(dim=1)
            ratio = torch.exp(new_log_probs - old_log_probs)
            
            # Advantages
            adv_tput = returns_tput - pred_tput.detach()
            adv_lat  = returns_lat  - pred_lat.detach()
            adv_retry= returns_retry- pred_retry.detach()
            
            # Weighted Advantage (Online Preference)
            adv_combined = (W_TPUT * adv_tput) - (W_LAT * adv_lat) - (W_RETRY * adv_retry)
            mean_adv = adv_combined.mean(dim=1)
            
            # Losses
            loss_tput = F.mse_loss(pred_tput, returns_tput)
            loss_lat  = F.mse_loss(pred_lat, returns_lat)
            loss_retry= F.mse_loss(pred_retry, returns_retry)
            critic_loss = loss_tput + loss_lat + loss_retry
            
            surr1 = ratio * mean_adv
            surr2 = torch.clamp(ratio, 1.0 - CLIP_EPS, 1.0 + CLIP_EPS) * mean_adv
            actor_loss = -torch.min(surr1, surr2).mean()
            
            lagrange_val = torch.exp(log_lagrange_lambda).detach()
            safety_penalty = lagrange_val * (pred_retry.mean())
            
            total_loss = actor_loss + critic_loss + safety_penalty
            
            optimizer.zero_grad()
            total_loss.backward(retain_graph=True)
            optimizer.step()
            
            loss_tracker['actor'] += actor_loss.item()
            loss_tracker['critic'] += critic_loss.item()
            loss_tracker['safety'] += safety_penalty.item()


        # Update Lambda
        lambda_loss = -torch.exp(log_lagrange_lambda) * (total_ep_cost - COST_LIMIT*50) 
        optimizer_lambda.zero_grad()
        lambda_loss.backward(retain_graph=True)
        optimizer_lambda.step()

        curr_lambda = torch.exp(log_lagrange_lambda).item()
        print(f"Ep {episode} | Tput: {total_ep_reward:.2f} | Retry: {total_ep_cost:.1f} | Lambda: {curr_lambda:.3f}")

        # --- WANDB LOGGING ---
        wandb.log({
            "episode": episode,
            "train/total_tput_reward": total_ep_reward,
            "train/total_retry_cost": total_ep_cost,
            "train/lambda": curr_lambda,
            "loss/actor": loss_tracker['actor'] / 5,
            "loss/critic": loss_tracker['critic'] / 5,
            "loss/safety_penalty": loss_tracker['safety'] / 5
        })

    wandb.finish()

if __name__ == "__main__":
    train()