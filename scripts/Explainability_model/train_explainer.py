import pandas as pd
import numpy as np
import pickle
import os
from Explainability.explainer import MultiAPExplainer
from Explainability.causal_model import CausalOutcomePredictor

# --- CONFIGURATION ---
# DATA_PATH = 

# Filenames (Adjust if yours are named differently)
OBS_FILENAME = 'observation_space_with_reward.csv' # User Note: Even if named this, we treat it as pure state
ACT_FILENAME = 'action_space.csv'

NUM_APS = 4
GNN_DIM = 8  # Set this to 0 if your current CSV doesn't have GNN embeddings yet

# 12 Base features per AP (Order must match state_space.py)
BASE_FEATURES = [
    "tx_power", "band_idx", "width_idx", "freq_norm",
    "dl_norm", "ul_norm", "rssi_norm", "retry_norm", "lat_norm",
    "rel_tp", "rel_retry", "rel_lat"
]

def train_offline():
    print("--- 1. Loading CSV Datasets ---")
    
    obs_path = os.path.join(DATA_PATH, OBS_FILENAME)
    act_path = os.path.join(DATA_PATH, ACT_FILENAME)
    
    if not os.path.exists(obs_path) or not os.path.exists(act_path):
        print(f"CRITICAL ERROR: Files not found.")
        print(f"Checked: {obs_path}")
        print(f"Checked: {act_path}")
        return

    # Load Data (Header=None because you mentioned they are raw CSVs)
    print("Reading CSVs... (This might take a moment)")
    states_df = pd.read_csv(obs_path, header=None)
    actions_df = pd.read_csv(act_path, header=None)
    
    # --- VERIFICATION ---
    num_samples, num_features = states_df.shape
    print(f"\n[Data Statistics]")
    print(f"Total Steps: {num_samples}")
    print(f"State Features: {num_features}")
    print(f"Action Dimensions: {actions_df.shape[1]}")
    
    # Check if features align with AP count
    expected_feats = NUM_APS * (12 + GNN_DIM)
    if num_features != expected_feats:
        print(f"\nWARNING: Feature mismatch!")
        print(f"Expected {expected_feats} features ({NUM_APS} APs * {12+GNN_DIM} feats)")
        print(f"Found {num_features} features.")
        print("Continuing anyway, but check your GNN_DIM setting.")

    # --- 2. Create Training Sets via Shifting ---
    # We predict t+1 based on t.
    
    # Input: State(t) and Action(t) [Rows 0 to N-1]
    states = states_df.iloc[:-1].values
    actions = actions_df.iloc[:-1].values
    
    # Target: State(t+1) [Rows 1 to N]
    next_states = states_df.iloc[1:].values
    
    print(f"\nTraining on {len(states)} valid transitions.")

    # --- 3. Train Explainer (State -> Action) ---
    print("\n--- Training Explainer (The Detective) ---")
    explainer = MultiAPExplainer(NUM_APS, BASE_FEATURES, features_per_ap=12, gnn_dim=GNN_DIM)
    explainer.train(states, actions)
    
    # Score check
    acc = explainer.model.score(states, actions)
    print(f"Explainer Accuracy (R^2): {acc:.4f} (Closer to 1.0 is better)")

    # --- 4. Train Predictor (State+Action -> Next State) ---
    print("\n--- Training Causal Model (The Oracle) ---")
    predictor = CausalOutcomePredictor(BASE_FEATURES) 
    predictor.train(states, actions, next_states)
    
    # Score check
    p_acc = predictor.model.score(np.hstack([states, actions]), next_states)
    print(f"Predictor Physics Score (R^2): {p_acc:.4f}")

    # --- 5. Save Models ---
    print("\nSaving models...")
    with open("arista_explainer.pkl", "wb") as f:
        pickle.dump(explainer, f)
    with open("arista_predictor.pkl", "wb") as f:
        pickle.dump(predictor, f)
        
    print("Success! Models saved as 'arista_explainer.pkl' and 'arista_predictor.pkl'")

if __name__ == "__main__":
    train_offline()