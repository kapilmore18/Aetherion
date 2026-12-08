import numpy as np

# Constants
MAX_THROUGHPUT_MBPS = 20.0    
MAX_LATENCY_US = 20000.0  

# --- REWARD PROFILES ---
REWARD_PROFILES = {
    "DEFAULT":         {"w_tput": 1.0, "w_lat": 0.5, "w_retry": 0.5},
    "VOICE_CRITICAL":  {"w_tput": 0.2, "w_lat": 2.0, "w_retry": 2.0},
    "HIGH_THROUGHPUT": {"w_tput": 2.0, "w_lat": 0.2, "w_retry": 0.5}
}

def calculate_step_reward(tp_data, retry_data, latency_data, profile_name="DEFAULT"):
    """
    Computes Reward using weights from the active profile.
    """
    weights = REWARD_PROFILES.get(profile_name, REWARD_PROFILES["DEFAULT"])
    
    total_reward = 0.0
    count = 0
    all_aps = set(tp_data.keys()) | set(retry_data.keys()) | set(latency_data.keys())
    
    for ap in all_aps:
        tput = tp_data.get(ap, {"dl_tp": 0.0})["dl_tp"]
        lat = latency_data.get(ap, 0.0)
        retry = retry_data.get(ap, 0.0)
        
        # Normalize
        n_tput = min(1.0, tput / MAX_THROUGHPUT_MBPS)
        n_lat = min(1.0, lat / MAX_LATENCY_US)
        n_retry = min(1.0, retry)
        
        # Weighted Score: Reward - Penalties
        score = (weights["w_tput"] * n_tput) - \
                (weights["w_lat"] * n_lat) - \
                (weights["w_retry"] * n_retry)
        
        total_reward += score
        count += 1
        
    return total_reward / count if count > 0 else 0.0