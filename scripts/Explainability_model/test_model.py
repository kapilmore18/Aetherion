import pandas as pd
import numpy as np
import os
from Explainability.explainer import MultiAPExplainer
from Explainability.causal_model import CausalOutcomePredictor
from Explainability.inference_utils import generate_arista_reason_code

# --- 1. CONFIGURATION ---
# Path to the folder containing your CSVs
# DATASET_ROOT = 

# Define Feature Names (Must match the order in state_space.py)
BASE_FEATURES = [
    "tx_power", "band_idx", "width_idx", "freq_norm",
    "dl_norm", "ul_norm", "rssi_norm", "retry_norm", "lat_norm",
    "rel_tp", "rel_retry", "rel_lat"
]
# If you have GNN embeddings in your CSV, add them here:
# BASE_FEATURES += [f"gnn_emb_{i}" for i in range(8)]

NUM_APS = 4  # Update this to match your actual AP count

def run_real_data_test():
    print("--- 1. Loading Your Real Datasets ---")
    
    # Load State Space (Features)
    obs_path = os.path.join(DATASET_ROOT, 'observation_space_with_reward.csv')
    if not os.path.exists(obs_path):
        print(f"Error: Could not find {obs_path}")
        return
    
    # Load as float (header=None based on your script)
    states_df = pd.read_csv(obs_path, header=None)
    
    # Load Action Space
    act_path = os.path.join(DATASET_ROOT, 'action_space.csv')
    actions_df = pd.read_csv(act_path, header=None)

    # basic validation
    print(f"States Shape: {states_df.shape}")
    print(f"Actions Shape: {actions_df.shape}")

    # --- 2. Data Preparation for Causal Inference ---
    # The Explainer needs: State -> Action
    X_explainer = states_df.values
    Y_explainer = actions_df.values

    # The Predictor needs: (State_t, Action_t) -> State_t+1
    # We create 'Next States' by shifting the dataframe up by 1 row
    # Row 0 predicts Row 1, Row 1 predicts Row 2, etc.
    
    # Drop the last row from inputs (since it has no future)
    X_predictor_states = states_df.iloc[:-1].values
    X_predictor_actions = actions_df.iloc[:-1].values
    
    # Target is the next row's state
    Y_predictor_next_states = states_df.iloc[1:].values

    print(f"Training Transitions: {len(X_predictor_states)} steps")

    # --- 3. Instantly Train Models ---
    print("\n--- Training Explainer (The Detective) ---")
    explainer = MultiAPExplainer(NUM_APS, BASE_FEATURES, features_per_ap=12, gnn_dim=0) # Set gnn_dim if needed
    explainer.train(X_explainer, Y_explainer)

    print("\n--- Training Causal Predictor (The Oracle) ---")
    predictor = CausalOutcomePredictor(BASE_FEATURES)
    predictor.train(X_predictor_states, X_predictor_actions, Y_predictor_next_states)

    print("Models trained successfully on real data.")

    # --- 4. Test on a Specific Real Step ---
    # Let's pick a random step from your data to see the explanation
    sample_idx = 100  # Arbitrary index
    if sample_idx >= len(states_df): sample_idx = 0
    
    print(f"\n--- Analysis of Step {sample_idx} ---")
    
    state_sample = X_explainer[sample_idx]
    action_sample = Y_explainer[sample_idx]
    
    # Get previous action (if idx=0, assume zeros)
    prev_action_sample = Y_explainer[sample_idx-1] if sample_idx > 0 else np.zeros_like(action_sample)

    # Run the Generator
    # We iterate through APs to see if any changed
    for i in range(NUM_APS):
        reason = generate_arista_reason_code(
            ap_idx=i,
            state=state_sample,
            action=action_sample,
            prev_action=prev_action_sample,
            explainer=explainer,
            predictor=predictor
        )
        
        if reason:
            print(f"AP_{i} Reason Code: {reason}")
        else:
            print(f"AP_{i}: No configuration change detected.")

if __name__ == "__main__":
    run_real_data_test()