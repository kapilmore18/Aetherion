import pandas as pd
import numpy as np
import os
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score
from Explainability.explainer import MultiAPExplainer
from Explainability.causal_model import CausalOutcomePredictor
from Explainability.inference_utils import generate_arista_reason_code

# --- CONFIGURATION ---
# DATA_PATH = 
OBS_FILENAME = 'observation_space_with_reward.csv'
ACT_FILENAME = 'action_space.csv'

NUM_APS = 4
BASE_FEATURES = [
    "tx_power", "band_idx", "width_idx", "freq_norm",
    "dl_norm", "ul_norm", "rssi_norm", "retry_norm", "lat_norm",
    "rel_tp", "rel_retry", "rel_lat"
]
GNN_DIM = 0

def run_validation():
    print("--- 1. Loading Datasets ---")
    obs_path = os.path.join(DATA_PATH, OBS_FILENAME)
    act_path = os.path.join(DATA_PATH, ACT_FILENAME)
    
    if not os.path.exists(obs_path) or not os.path.exists(act_path):
        print("Error: Files not found.")
        return

    # Load Full Data
    states_full = pd.read_csv(obs_path, header=None).values
    actions_full = pd.read_csv(act_path, header=None).values
    
    # Create "Next State" targets by shifting
    # X = States[0 to N-1], Actions[0 to N-1]
    # Y = States[1 to N]
    X_states = states_full[:-1]
    X_actions = actions_full[:-1]
    Y_next_states = states_full[1:]
    
    print(f"Total Samples Available: {len(X_states)}")

    # --- 2. TRAIN / TEST SPLIT ---
    print("\n--- 2. Splitting Data (80% Train, 20% Test) ---")
    
    # We split indices so we can keep states/actions aligned
    indices = np.arange(len(X_states))
    train_idx, test_idx = train_test_split(indices, test_size=0.2, random_state=42, shuffle=True)
    
    # Create the sets
    X_state_train, X_state_test = X_states[train_idx], X_states[test_idx]
    X_action_train, X_action_test = X_actions[train_idx], X_actions[test_idx]
    Y_next_train, Y_next_test = Y_next_states[train_idx], Y_next_states[test_idx]

    print(f"Training Set: {len(X_state_train)} samples")
    print(f"Testing Set:  {len(X_state_test)} samples")

    # --- 3. TRAIN MODELS (Only on Training Data) ---
    print("\n--- 3. Training Models on TRAIN set ---")
    
    # A. Explainer (Mimics Policy: State -> Action)
    explainer = MultiAPExplainer(NUM_APS, BASE_FEATURES, features_per_ap=12, gnn_dim=GNN_DIM)
    explainer.train(X_state_train, X_action_train)
    
    # B. Predictor (Learns Physics: State+Action -> Next State)
    predictor = CausalOutcomePredictor(BASE_FEATURES)
    predictor.train(X_state_train, X_action_train, Y_next_train)
    
    # --- 4. EVALUATE ON TEST SET ---
    print("\n--- 4. Evaluating on TEST set (Unseen Data) ---")
    
    # Evaluate Explainer Accuracy (Does it predict the RL agent's action?)
    pred_actions = explainer.model.predict(X_state_test)
    explainer_r2 = r2_score(X_action_test, pred_actions)
    print(f"Explainer Fidelity (R^2): {explainer_r2:.4f} (Should be > 0.8)")
    
    # Evaluate Predictor Accuracy (Does it predict the physics correctly?)
    # Input for predictor is Stack(State, Action)
    test_inputs = np.hstack([X_state_test, X_action_test])
    pred_next_states = predictor.model.predict(test_inputs)
    predictor_r2 = r2_score(Y_next_test, pred_next_states)
    print(f"Predictor Physics Accuracy (R^2): {predictor_r2:.4f} (Should be > 0.6)")

    # --- 5. GENERATE SAMPLE REASONS (Qualitative Test) ---
    print("\n--- 5. Sample Reason Codes from TEST set ---")
    print("(These are generated for data the model has NEVER seen before)\n")
    
    # Pick 3 random samples from the test set
    sample_indices = np.random.choice(len(X_state_test), 3, replace=False)
    
    for i, idx in enumerate(sample_indices):
        state = X_state_test[idx]
        action = X_action_test[idx]
        
        # Note: In a shuffled test set, we don't strictly have "prev_action" easily available 
        # for a specific row unless we track indices carefully. 
        # For this demo, we'll assume prev_action was 'no change' or use the random previous row 
        # just to test the text generation logic.
        prev_action = np.zeros_like(action) 
        
        print(f"Sample {i+1} (Test Index {idx}):")
        for ap in range(NUM_APS):
            reason = generate_arista_reason_code(ap, state, action, prev_action, explainer, predictor)
            if reason:
                print(f"  AP_{ap}: {reason}")
        print("-" * 30)

if __name__ == "__main__":
    run_validation()