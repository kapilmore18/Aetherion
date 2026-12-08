import os
import numpy as np
import pandas as pd
from tqdm import tqdm

# --- Configuration ---
DATASET_ROOT = r'-----'

def generate_action_dataset(root_folder):
    all_actions = []
    
    # 1. Locate and Sort Steps
    steps_folder = os.path.join(root_folder, 'steps')
    if not os.path.exists(steps_folder):
        raise FileNotFoundError(f"Could not find 'steps' folder in {root_folder}")

    subfolders = [f for f in os.listdir(steps_folder) if f.startswith('step_')]
    subfolders.sort()  # Critical: Must match observation script sorting
    
    print(f"Found {len(subfolders)} steps. Extracting actions...")

    # 2. Iterate and Load
    for step_name in tqdm(subfolders, desc="Processing Actions"):
        subdir = os.path.join(steps_folder, step_name)
        action_path = os.path.join(subdir, 'action.npy')
        
        # Strict Mode: Crash if file is missing (ensures alignment)
        if not os.path.exists(action_path):
            raise FileNotFoundError(f"Missing action.npy in {step_name}")
            
        try:
            # Load the .npy file
            action_vector = np.load(action_path)
            
            # Ensure it's a flat 1D array (flatten if needed)
            action_vector = action_vector.flatten()
            
            all_actions.append(action_vector)
            
        except Exception as e:
            raise RuntimeError(f"Error reading {step_name}: {e}")

    # 3. Save to CSV
    if all_actions:
        output_path = os.path.join(root_folder, 'action_space.csv')
        
        # Save without header/index to match your format
        pd.DataFrame(all_actions).to_csv(output_path, index=False, header=False)
        
        print(f"\nSuccess! Processed {len(all_actions)} rows.")
        print(f"Shape of one action: {all_actions[0].shape}")
        print(f"Saved to: {output_path}")
    else:
        print("No actions found.")

if __name__ == "__main__":
    generate_action_dataset(DATASET_ROOT)