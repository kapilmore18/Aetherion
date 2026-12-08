import os
import json
import pandas as pd
import numpy as np
from tqdm import tqdm
from state_space import (
    get_throughput_metrics, 
    get_retry_metrics, 
    get_latency_metrics
)

# --- 1. System Configuration ---
# DATASET_ROOT = r'D:\RL_dataset_raw\bhuvan_5000'
# DATASET_ROOT=r'D:\RL_dataset_raw\hariharan_10000\datasets_continuous_steps'
DATASET_ROOT = r'D:\RL_dataset_raw\Ashish_3620'

# Normalization Constants (MUST match your State Space script)
MAX_THROUGHPUT_MBPS = 20.0    
MAX_LATENCY_US = 20000.0  # Normalized against 20ms
W_TPUT  = 1.0
W_LAT   = 0.5
W_RETRY = 0.5

# --- 2. Reward Calculation ---

def calculate_step_reward(tp_data, retry_data, latency_data):
    """
    Computes the Global Average Reward for the current step.
    """
    total_reward = 0.0
    count = 0
    
    # Identify all active APs
    all_aps = set(tp_data.keys()) | set(retry_data.keys()) | set(latency_data.keys())
    
    for ap in all_aps:
        # Get raw values
        tput = tp_data.get(ap, {"dl_tp": 0.0})["dl_tp"]
        lat = latency_data.get(ap, 0.0)
        retry = retry_data.get(ap, 0.0)
        
        # Normalize (Exactly as in State Space)
        norm_tput = min(1.0, tput / MAX_THROUGHPUT_MBPS)
        norm_lat = min(1.0, lat / MAX_LATENCY_US)
        norm_retry = min(1.0, retry)
        
        # Weighted Sum
        ap_reward = (W_TPUT * norm_tput) - (W_LAT * norm_lat) - (W_RETRY * norm_retry)
        
        total_reward += ap_reward
        count += 1
        
    if count == 0:
        return 0.0
        
    return total_reward / count

# --- 3. Main Execution ---

def generate_reward_dataset(root_folder):
    all_rewards = []
    
    steps_folder = os.path.join(root_folder, 'steps')
    if not os.path.exists(steps_folder):
        raise FileNotFoundError(f"Could not find 'steps' folder in {root_folder}")

    subfolders = [f for f in os.listdir(steps_folder) if f.startswith('step_')]
    subfolders.sort()
    
    print(f"Processing {len(subfolders)} steps for REWARD generation...")

    for step_name in tqdm(subfolders, desc="Generating Rewards"):
        subdir = os.path.join(steps_folder, step_name)
        
        # Paths
        json_path = os.path.join(subdir, 'ap_configs.json')
        tp_path = os.path.join(subdir, 'link.parquet')
        retry_path = os.path.join(subdir, 'backoff.parquet')
        
        # Only process if config exists (valid step)
        if os.path.exists(json_path):
            # 1. Load Metrics
            tp_data = get_throughput_metrics(tp_path)
            retry_data = get_retry_metrics(retry_path)
            latency_data = get_latency_metrics(retry_path, tp_path)
            
            # 2. Calculate Reward
            step_reward = calculate_step_reward(tp_data, retry_data, latency_data)
            
            # 3. Store as list (so it becomes a CSV row)
            all_rewards.append([step_reward])

    if all_rewards:
        output_path = os.path.join(root_folder, 'reward_space.csv')
        # Save as CSV without header
        pd.DataFrame(all_rewards).to_csv(output_path, index=False, header=False)
        print(f"\nSuccess! Saved to: {output_path}")
    else:
        print("No rewards generated.")

if __name__ == "__main__":
    generate_reward_dataset(DATASET_ROOT)