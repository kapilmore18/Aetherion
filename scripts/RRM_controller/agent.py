import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.distributions import Normal, TanhTransform, TransformedDistribution
import numpy as np
from copy import deepcopy
from typing import Tuple
import os

# ==========================================
# 0. TUNABLE HYPERPARAMETERS (CONFIGURATION)
# ==========================================
CQL_CONFIG = {
    # --- Learning Rates ---
    "policy_lr": 3e-5,          # Actor learning rate
    "qf_lr": 3e-4,              # Critic learning rate
    
    # --- Bellman Parameters ---
    "discount": 0.99,           # Discount factor (gamma)
    "soft_target_tau": 5e-3,    # Target network update rate (tau)
    
    # --- CQL Specifics for Fine-Tuning ---
    # Set cql_alpha > 0 to maintain some conservatism during fine-tuning.
    # Set to 0.0 for pure SAC-style online learning.
    "cql_alpha": 10.0,          # Weight of CQL loss (Higher = More Conservative)
    "cql_n_actions": 10,        # Number of random actions to sample for CQL loss
    "cql_temp": 1.0,            # Temperature for LogSumExp
    "cql_clip_diff_min": -1000, 
    "cql_clip_diff_max": 1000, 
    
    # --- Architecture ---
    "orthogonal_init": True,    # Use orthogonal initialization for weights
    "hidden_size": 256,         # Neuron count in hidden layers
    "buffer_size": 100000,      # Replay buffer capacity for online data
}

# ==========================================
# 1. HELPER FUNCTIONS & NETWORK COMPONENTS
# ==========================================

def extend_and_repeat(tensor: torch.Tensor, dim: int, repeat: int) -> torch.Tensor:
    return tensor.unsqueeze(dim).repeat_interleave(repeat, dim=dim)

def init_module_weights(module: torch.nn.Module, orthogonal_init: bool = False):
    if isinstance(module, nn.Linear):
        if orthogonal_init:
            nn.init.orthogonal_(module.weight, gain=np.sqrt(2))
            nn.init.constant_(module.bias, 0.0)
        else:
            nn.init.xavier_uniform_(module.weight, gain=1e-2)

class Scalar(nn.Module):
    def __init__(self, init_value: float):
        super().__init__()
        self.constant = nn.Parameter(torch.tensor(init_value, dtype=torch.float32))
    def forward(self) -> nn.Parameter:
        return self.constant

class ReparameterizedTanhGaussian(nn.Module):
    def __init__(
        self, log_std_min: float = -20.0, log_std_max: float = 2.0, no_tanh: bool = False
    ):
        super().__init__()
        self.log_std_min = log_std_min
        self.log_std_max = log_std_max
        self.no_tanh = no_tanh

    def forward(
        self, mean: torch.Tensor, log_std: torch.Tensor, deterministic: bool = False
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        log_std = torch.clamp(log_std, self.log_std_min, self.log_std_max)
        std = torch.exp(log_std)
        
        action_distribution = TransformedDistribution(
            Normal(mean, std), TanhTransform(cache_size=1)
        )

        if deterministic:
            action_sample = torch.tanh(mean)
        else:
            # Use reparameterization trick for exploration during training
            action_sample = action_distribution.rsample() 

        log_prob = torch.sum(action_distribution.log_prob(action_sample), dim=-1)
        return action_sample, log_prob

class TanhGaussianPolicy(nn.Module):
    def __init__(
        self,
        state_dim: int,
        action_dim: int,
        max_action: float = 1.0,
        log_std_multiplier: float = 1.0,
        log_std_offset: float = -1.0,
        orthogonal_init: bool = False,
        no_tanh: bool = False,
    ):
        super().__init__()
        self.action_dim = action_dim
        self.max_action = max_action
        
        # Actor Network Architecture (Matching the one in your checkpoint)
        self.base_network = nn.Sequential(
            nn.Linear(state_dim, CQL_CONFIG["hidden_size"]),
            nn.ReLU(),
            nn.Linear(CQL_CONFIG["hidden_size"], CQL_CONFIG["hidden_size"]),
            nn.ReLU(),
            nn.Linear(CQL_CONFIG["hidden_size"], CQL_CONFIG["hidden_size"]),
            nn.ReLU(),
            nn.Linear(CQL_CONFIG["hidden_size"], 2 * action_dim), # Outputs mean and log_std
        )

        if orthogonal_init:
            self.base_network.apply(lambda m: init_module_weights(m, True))

        self.log_std_multiplier = Scalar(log_std_multiplier)
        self.log_std_offset = Scalar(log_std_offset)
        self.tanh_gaussian = ReparameterizedTanhGaussian(no_tanh=no_tanh)

    def forward(
        self,
        observations: torch.Tensor,
        deterministic: bool = False,
        repeat: int = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        if repeat is not None:
            observations = extend_and_repeat(observations, 1, repeat)
        
        base_network_output = self.base_network(observations)
        mean, log_std = torch.split(base_network_output, self.action_dim, dim=-1)
        log_std = self.log_std_multiplier() * log_std + self.log_std_offset()
        actions, log_probs = self.tanh_gaussian(mean, log_std, deterministic)
        return self.max_action * actions, log_probs

class FullyConnectedQFunction(nn.Module):
    def __init__(
        self,
        observation_dim: int,
        action_dim: int,
        orthogonal_init: bool = False,
        n_hidden_layers: int = 3,
    ):
        super().__init__()
        
        layers = [nn.Linear(observation_dim + action_dim, CQL_CONFIG["hidden_size"]), nn.ReLU()]
        for _ in range(n_hidden_layers - 1):
            layers.append(nn.Linear(CQL_CONFIG["hidden_size"], CQL_CONFIG["hidden_size"]))
            layers.append(nn.ReLU())
        layers.append(nn.Linear(CQL_CONFIG["hidden_size"], 1))

        self.network = nn.Sequential(*layers)

        if orthogonal_init:
            self.network.apply(lambda m: init_module_weights(m, True))

    def forward(self, observations: torch.Tensor, actions: torch.Tensor) -> torch.Tensor:
        multiple_actions = False
        batch_size = observations.shape[0]
        
        # Handle CQL sampling where multiple actions are sampled per state
        if actions.ndim == 3 and observations.ndim == 2:
            multiple_actions = True
            observations = extend_and_repeat(observations, 1, actions.shape[1]).reshape(
                -1, observations.shape[-1]
            )
            actions = actions.reshape(-1, actions.shape[-1])
            
        input_tensor = torch.cat([observations, actions], dim=-1)
        q_values = torch.squeeze(self.network(input_tensor), dim=-1)
        
        if multiple_actions:
            q_values = q_values.reshape(batch_size, -1)
        return q_values

# ==========================================
# 2. REPLAY BUFFER (For Online Data)
# ==========================================

class ReplayBuffer:
    def __init__(self, state_dim: int, action_dim: int, buffer_size: int, device: str = "cpu"):
        self._buffer_size = buffer_size
        self._pointer = 0
        self._size = 0
        self._device = device

        self._states = torch.zeros((buffer_size, state_dim), dtype=torch.float32, device=device)
        self._actions = torch.zeros((buffer_size, action_dim), dtype=torch.float32, device=device)
        self._rewards = torch.zeros((buffer_size, 1), dtype=torch.float32, device=device)
        self._next_states = torch.zeros((buffer_size, state_dim), dtype=torch.float32, device=device)
        self._dones = torch.zeros((buffer_size, 1), dtype=torch.float32, device=device)

    def add(self, state, action, reward, next_state, done):
        # Convert all to tensors and store
        self._states[self._pointer] = torch.tensor(state, dtype=torch.float32, device=self._device)
        self._actions[self._pointer] = torch.tensor(action, dtype=torch.float32, device=self._device)
        self._rewards[self._pointer] = torch.tensor([reward], dtype=torch.float32, device=self._device)
        self._next_states[self._pointer] = torch.tensor(next_state, dtype=torch.float32, device=self._device)
        self._dones[self._pointer] = torch.tensor([float(done)], dtype=torch.float32, device=self._device)

        self._pointer = (self._pointer + 1) % self._buffer_size
        self._size = min(self._size + 1, self._buffer_size)

    def sample(self, batch_size: int):
        indices = np.random.randint(0, self._size, size=batch_size)
        return (
            self._states[indices],
            self._actions[indices],
            self._rewards[indices],
            self._next_states[indices],
            self._dones[indices]
        )
    
    @property
    def size(self):
        return self._size

# ==========================================
# 3. MAIN AGENT (With Fine-Tuning Logic)
# ==========================================

class PreTrainedRLAgent:
    def __init__(
        self, 
        checkpoint_path, 
        num_aps, 
        device='cpu'
    ):
        self.device = torch.device(device)
        self.num_aps = num_aps
        
        # Dimensions (Assuming 4 APs: 4*12=48 state, 4*4=16 action)
        self.state_dim = num_aps * 12 
        self.action_dim = num_aps * 4 

        # Load Hyperparameters
        self.discount = CQL_CONFIG["discount"]
        self.tau = CQL_CONFIG["soft_target_tau"]
        self.cql_alpha = CQL_CONFIG["cql_alpha"]
        self.cql_n_actions = CQL_CONFIG["cql_n_actions"]
        self.cql_temp = CQL_CONFIG["cql_temp"]
        self.cql_clip_diff_min = CQL_CONFIG["cql_clip_diff_min"]
        self.cql_clip_diff_max = CQL_CONFIG["cql_clip_diff_max"]
        self.target_entropy = -float(self.action_dim) 

        # --- 1. Initialize Networks ---
        self.actor = TanhGaussianPolicy(
            self.state_dim, self.action_dim, max_action=1.0, orthogonal_init=CQL_CONFIG["orthogonal_init"]
        ).to(self.device)
        
        # Two Critics for clipped double Q-learning
        self.critic_1 = FullyConnectedQFunction(
            self.state_dim, self.action_dim, orthogonal_init=CQL_CONFIG["orthogonal_init"]
        ).to(self.device)
        
        self.critic_2 = FullyConnectedQFunction(
            self.state_dim, self.action_dim, orthogonal_init=CQL_CONFIG["orthogonal_init"]
        ).to(self.device)
        
        # Target Networks (copies of Critics for stable updates)
        self.target_critic_1 = deepcopy(self.critic_1).to(self.device)
        self.target_critic_2 = deepcopy(self.critic_2).to(self.device)

        # --- 2. Initialize Optimizers ---
        self.actor_optimizer = torch.optim.Adam(self.actor.parameters(), lr=CQL_CONFIG["policy_lr"])
        self.critic_1_optimizer = torch.optim.Adam(self.critic_1.parameters(), lr=CQL_CONFIG["qf_lr"])
        self.critic_2_optimizer = torch.optim.Adam(self.critic_2.parameters(), lr=CQL_CONFIG["qf_lr"])

        # --- 3. Alpha (Entropy) Optimization ---
        # Temperature parameter for entropy
        self.log_alpha = Scalar(0.0).to(self.device)
        self.alpha_optimizer = torch.optim.Adam(self.log_alpha.parameters(), lr=CQL_CONFIG["policy_lr"])
        
        # --- 4. Replay Buffer ---
        self.buffer = ReplayBuffer(self.state_dim, self.action_dim, buffer_size=CQL_CONFIG["buffer_size"], device=self.device)

        # --- 5. Load Checkpoint ---
        self._load_checkpoint(checkpoint_path)

    def _load_checkpoint(self, path):
        """Loads all networks and optimizers from the checkpoint file."""
        if not path or not os.path.exists(path):
            print("[Agent] No valid checkpoint path provided. Starting fresh.")
            return
            
        print(f"[Agent] Loading checkpoint: {path}")
        try:
            # 1. Enable loading of custom objects (weights_only=False)
            # We assume the checkpoint is safe because it is your own file.
            checkpoint = torch.load(path, map_location=self.device, weights_only=False)
            
            if 'actor' in checkpoint:
                self.actor.load_state_dict(checkpoint['actor'])
                self.critic_1.load_state_dict(checkpoint['critic_1'])
                self.critic_2.load_state_dict(checkpoint['critic_2'])
                self.target_critic_1.load_state_dict(checkpoint['critic1_target'])
                self.target_critic_2.load_state_dict(checkpoint['critic2_target'])
                
                self.actor_optimizer.load_state_dict(checkpoint['actor_optim'])
                self.critic_1_optimizer.load_state_dict(checkpoint['critic_1_optimizer'])
                self.critic_2_optimizer.load_state_dict(checkpoint['critic_2_optimizer'])
                
                # --- FIX FOR SCALAR LOADING ---
                if 'sac_log_alpha' in checkpoint:
                    loaded_alpha = checkpoint['sac_log_alpha']
                    
                    # Case A: It is a dictionary (Standard PyTorch save)
                    if isinstance(loaded_alpha, dict):
                        self.log_alpha.load_state_dict(loaded_alpha)
                        
                    # Case B: It is the Scalar Object itself (Your specific error case)
                    # We call .state_dict() on the loaded object to get the weights
                    elif hasattr(loaded_alpha, 'state_dict'):
                        self.log_alpha.load_state_dict(loaded_alpha.state_dict())
                        
                    # Case C: Fallback - try copying data directly if it's a Parameter
                    elif isinstance(loaded_alpha, torch.nn.Parameter):
                         self.log_alpha.constant.data.copy_(loaded_alpha.data)

                if 'sac_log_alpha_optim' in checkpoint:
                     self.alpha_optimizer.load_state_dict(checkpoint['sac_log_alpha_optim'])
                
                print("[Agent] Full CQL State Loaded successfully for fine-tuning.")
            else:
                # Partial load logic
                self.actor.base_network.load_state_dict(checkpoint, strict=False)
                print("[Agent] Partial/Raw weights loaded for Actor.")
                
            self.actor.train()
            
        except Exception as e:
            print(f"[Agent] Warning: Could not load checkpoint. Error details: {e}")
            print("[Agent] Using random init (Training from scratch).")

    @torch.no_grad()
    def get_action(self, state, eval_mode=False, num_aps_unused=None):
        """
        Decides an action. Use deterministic=False for exploration/fine-tuning.
        """
        state_tensor = torch.FloatTensor(state).unsqueeze(0).to(self.device)
        
        # eval_mode=False ensures exploration noise (sampling from the Gaussian) is used
        action, _ = self.actor(state_tensor, deterministic=eval_mode) 
        return action.cpu().numpy().flatten()

    def remember(self, state, action, reward, next_state, done):
        """Stores a new experience tuple in the replay buffer."""
        self.buffer.add(state, action, reward, next_state, done)

    def train_step(self, batch_size=32):
        """
        Performs one step of CQL fine-tuning.
        Returns a dictionary of separate losses for logging.
        """
        # 1. Check if we have enough data to train
        if self.buffer.size < batch_size:
            return {
                "critic_loss": 0.0,
                "actor_loss": 0.0,
                "alpha_loss": 0.0,
                "alpha_value": 0.0,
                "cql_loss": 0.0
            }

        states, actions, rewards, next_states, dones = self.buffer.sample(batch_size)
        
        # -----------------------------------------------------
        # 2. Update Alpha (Entropy Temperature)
        # -----------------------------------------------------
        with torch.no_grad():
            _, log_pi = self.actor(states)
        
        alpha_loss = -(self.log_alpha() * (log_pi + self.target_entropy).detach()).mean()
        self.alpha_optimizer.zero_grad()
        alpha_loss.backward()
        self.alpha_optimizer.step()
        alpha = self.log_alpha().exp()

        # -----------------------------------------------------
        # 3. Compute Bellman Target
        # -----------------------------------------------------
        with torch.no_grad():
            new_next_actions, next_log_pi = self.actor(next_states)
            q1_next = self.target_critic_1(next_states, new_next_actions)
            q2_next = self.target_critic_2(next_states, new_next_actions)
            min_q_next = torch.min(q1_next, q2_next) - alpha * next_log_pi
            td_target = rewards.squeeze(-1) + self.discount * (1 - dones.squeeze(-1)) * min_q_next

        # -----------------------------------------------------
        # 4. Compute Critic Loss (MSE + CQL Regularization)
        # -----------------------------------------------------
        q1_pred = self.critic_1(states, actions)
        q2_pred = self.critic_2(states, actions)
        qf1_loss = F.mse_loss(q1_pred, td_target.detach())
        qf2_loss = F.mse_loss(q2_pred, td_target.detach())

        # --- CQL Parts ---
        cql_random_actions = torch.FloatTensor(batch_size, self.cql_n_actions, self.action_dim).uniform_(-1, 1).to(self.device)
        cql_curr_actions, _ = self.actor(states, repeat=self.cql_n_actions)
        
        q1_rand = self.critic_1(states, cql_random_actions).view(batch_size, self.cql_n_actions)
        q2_rand = self.critic_2(states, cql_random_actions).view(batch_size, self.cql_n_actions)
        q1_curr = self.critic_1(states, cql_curr_actions).view(batch_size, self.cql_n_actions)
        q2_curr = self.critic_2(states, cql_curr_actions).view(batch_size, self.cql_n_actions)
        
        cat_q1 = torch.cat([q1_rand, q1_curr], dim=1)
        cat_q2 = torch.cat([q2_rand, q2_curr], dim=1)
        
        cql_q1_ood = torch.logsumexp(cat_q1 / self.cql_temp, dim=1) * self.cql_temp
        cql_q2_ood = torch.logsumexp(cat_q2 / self.cql_temp, dim=1) * self.cql_temp
        
        cql_qf1_diff = torch.clamp(cql_q1_ood - q1_pred, self.cql_clip_diff_min, self.cql_clip_diff_max).mean()
        cql_qf2_diff = torch.clamp(cql_q2_ood - q2_pred, self.cql_clip_diff_min, self.cql_clip_diff_max).mean()
        
        cql_loss_term = (self.cql_alpha * (cql_qf1_diff + cql_qf2_diff))
        q_loss = qf1_loss + qf2_loss + cql_loss_term

        self.critic_1_optimizer.zero_grad()
        self.critic_2_optimizer.zero_grad()
        q_loss.backward()
        self.critic_1_optimizer.step()
        self.critic_2_optimizer.step()

        # -----------------------------------------------------
        # 5. Update Actor (Policy)
        # -----------------------------------------------------
        new_actions, log_pi = self.actor(states)
        q1_pi = self.critic_1(states, new_actions)
        q2_pi = self.critic_2(states, new_actions)
        min_q_pi = torch.min(q1_pi, q2_pi)
        policy_loss = (alpha * log_pi - min_q_pi).mean()

        self.actor_optimizer.zero_grad()
        policy_loss.backward()
        self.actor_optimizer.step()

        # -----------------------------------------------------
        # 6. Soft Updates
        # -----------------------------------------------------
        def soft_update(target, source, tau):
            for param, target_param in zip(source.parameters(), target.parameters()):
                target_param.data.copy_(tau * param.data + (1 - tau) * target_param.data)
        soft_update(self.target_critic_1, self.critic_1, self.tau)
        soft_update(self.target_critic_2, self.critic_2, self.tau)

        return {
            "critic_loss": (qf1_loss + qf2_loss).item(),
            "actor_loss": policy_loss.item(),
            "alpha_loss": alpha_loss.item(),
            "alpha_value": alpha.item(),
            "cql_loss": cql_loss_term.item()
        }