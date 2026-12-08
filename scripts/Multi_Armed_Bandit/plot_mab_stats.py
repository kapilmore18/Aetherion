import json
import matplotlib.pyplot as plt
import numpy as np
import os

# --- Configuration ---
STATE_FILE = 'mab_state.json'

CHANNEL_LABELS = [
    '1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12', '13',
    '36', '40', '44', '48',
    '149', '153', '157', '161', '165'
]

def plot_mab_stats():
    if not os.path.exists(STATE_FILE):
        print(f"Error: {STATE_FILE} not found.")
        return

#     # 1. Load Data
    try:
        with open(STATE_FILE, 'r') as f:
            data = json.load(f)
        
        counts = data.get('counts', [])
        values = data.get('values', [])
        
        if len(counts) != len(CHANNEL_LABELS):
            print(f"Warning: Data size ({len(counts)}) does not match label size ({len(CHANNEL_LABELS)}).")
            # Truncate or extend labels to match data to prevent crash
            labels = CHANNEL_LABELS[:len(counts)]
        else:
            labels = CHANNEL_LABELS
        
        ratio_metric = np.divide(values, counts, out=np.zeros_like(values), where=counts!=0)

    except Exception as e:
        print(f"Error reading JSON: {e}")
        return

    # 3. Setup Plot - Reduced Size and Adjusted Layout
    x = np.arange(len(CHANNEL_LABELS))
    
    # Changed figsize from (14, 12) to (12, 10) to make it slightly smaller
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 10), sharex=True)

    # --- PLOT 1 ---
    ax1.bar(x, counts, color='skyblue', alpha=0.8)
    ax1.set_ylabel('Visits', fontsize=10, fontweight='bold')
    ax1.set_title('Metric 1: Interferance Probability', fontsize=12)
    ax1.grid(axis='y', linestyle='--', alpha=0.5)

    # --- PLOT 2 ---
    ax2.bar(x, values, color='orange', alpha=0.8)
    ax2.set_ylabel('Avg Reward', fontsize=10, fontweight='bold')
    ax2.set_title('Metric 2: Channel Quality (Interference Prob)', fontsize=12)
    ax2.set_ylim(0, 1.0)
    ax2.grid(axis='y', linestyle='--', alpha=0.5)

    # --- PLOT 3 ---
    ax3.bar(x, ratio_metric, color='green', alpha=0.8)
    ax3.set_ylabel('Reward / Visits', fontsize=10, fontweight='bold')
    ax3.set_title('Metric 3: Efficiency (High Potential)', fontsize=12)
    ax3.grid(axis='y', linestyle='--', alpha=0.5)

    # Formatting X-Axis
    plt.xlabel('Channel Number', fontsize=12)
    plt.xticks(x, CHANNEL_LABELS, rotation=45, ha='right') # Added ha='right' to prevent overlap
    
    # Explicitly adjust layout to prevent cutoff
    # rect=[left, bottom, right, top]
    plt.tight_layout(rect=[0, 0.05, 1, 0.95]) 
    
    # 4. Save
    output_img = 'mab_metrics_3panel.png'
    plt.savefig(output_img)
    print(f"Plot saved to {output_img}")
    plt.show()

if __name__ == "__main__":
    plot_mab_stats()