import os
import json
import pandas as pd
import numpy as np
from tqdm import tqdm

# --- 1. System Configuration ---
DATASET_ROOT = r'F:\dataset_1'

# Normalization Constants
MAX_THROUGHPUT_MBPS = 20.0    
MAX_POWER_DBM = 100.0
RSSI_MIN = -95.0
RSSI_MAX = -30.0
MAX_LATENCY_US = 20000.0  # Normalized against 20ms (Backoff Time)

BAND_LIMITS = {
    "2.4": {"min": 2412, "max": 2472},
    "5":   {"min": 5180, "max": 5825}
}

# --- 2. Metric Loaders ---

def get_throughput_metrics(filepath):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Missing required file: {filepath}")

    metrics = {}
    df = pd.read_parquet(filepath)
    data_df = df[df['Packet Id'] != 0].copy()
    
    if data_df.empty:
        return {}

    ap_names = [n for n in data_df['Transmitter'].unique() if 'ACCESS_POINT' in str(n).upper()]
    
    for ap in ap_names:
        dl_rows = data_df[data_df['Transmitter'] == ap]
        dl_tp = dl_rows['Throughput(Mbps)'].mean() if not dl_rows.empty else 0.0
        
        ul_rows = data_df[data_df['Receiver'] == ap]
        ul_tp = ul_rows['Throughput(Mbps)'].mean() if not ul_rows.empty else 0.0
        
        metrics[ap] = {"dl_tp": dl_tp, "ul_tp": ul_tp}
        
    return metrics

def get_retry_metrics(filepath):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Missing required file: {filepath}")

    metrics = {}
    df = pd.read_parquet(filepath)
    data_df = df[df['PacketId'] != 0].copy()
    
    ap_names = [n for n in data_df['Device Name'].unique() if 'ACCESS_POINT' in str(n).upper()]
    
    for ap in ap_names:
        ap_rows = data_df[data_df['Device Name'] == ap]
        if not ap_rows.empty:
            retry_count = len(ap_rows[ap_rows['RetryCount'] > 0])
            metrics[ap] = retry_count / len(ap_rows)
        else:
            metrics[ap] = 0.0
            
    return metrics

def get_latency_metrics(backoff_path, link_path):
    """ Calculates P95 Backoff Latency (Access Delay) per AP. """
    if not os.path.exists(backoff_path) or not os.path.exists(link_path):
        raise FileNotFoundError(f"Missing files for latency calc")

    metrics = {}
    backoff_df = pd.read_parquet(backoff_path)
    link_df = pd.read_parquet(link_path)

    if backoff_df.empty or link_df.empty:
        return {}

    # 1. Sum Backoff Time per Packet
    packet_latency = backoff_df.groupby(["Device Name", "PacketId"])["BackOffTime"].sum().reset_index()

    # 2. Map Clients to APs
    link_dl = link_df[
        (link_df["Transmitter"].astype(str).str.upper().str.startswith("ACCESS_POINT")) & 
        (link_df["Receiver"].astype(str).str.upper().str.startswith("WIRELESS_NODE"))
    ].copy()

    if link_dl.empty:
        return {}

    mapping = link_dl.groupby(["Receiver", "Transmitter"]).size().reset_index(name="cnt")
    mapping = mapping.sort_values("cnt", ascending=False).drop_duplicates("Receiver")
    mapping = mapping[["Receiver", "Transmitter"]].rename(
        columns={"Receiver": "Device Name", "Transmitter": "AP"}
    )

    # 3. Merge & Compute P95
    merged = pd.merge(packet_latency, mapping, on="Device Name", how="inner")
    
    if merged.empty:
        return {}

    per_ap_p95 = merged.groupby("AP")["BackOffTime"].quantile(0.95).reset_index()
    
    for _, row in per_ap_p95.iterrows():
        metrics[row["AP"]] = row["BackOffTime"]

    return metrics

def get_rssi_metrics(filepath):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Missing required file: {filepath}")

    metrics = {}
    df = pd.read_parquet(filepath)
    
    all_transmitters = df['Transmitter Name'].unique()
    ap_names = [n for n in all_transmitters if isinstance(n, str) and 'ACCESS_POINT' in n.upper()]
    
    for ap in ap_names:
        ap_rows = df[df['Transmitter Name'] == ap]
        if not ap_rows.empty and 'Rx_Power(dBm)' in ap_rows.columns:
            metrics[ap] = ap_rows['Rx_Power(dBm)'].mean()
        else:
            metrics[ap] = RSSI_MIN 
            
    return metrics

# --- 4. Vector Assembly ---

def get_observation_vector(json_path, tp_path, retry_path, rssi_path):
    with open(json_path, 'r') as f:
        config = json.load(f)
    
    sorted_aps = sorted(config.keys())
    
    # Load Metrics
    tp_data = get_throughput_metrics(tp_path)
    retry_data = get_retry_metrics(retry_path)
    rssi_data = get_rssi_metrics(rssi_path)
    latency_data = get_latency_metrics(retry_path, tp_path)

    # Globals
    total_network_tp = sum(d['dl_tp'] + d['ul_tp'] for d in tp_data.values())
    if total_network_tp == 0: total_network_tp = 1.0
    
    avg_network_retry = np.mean(list(retry_data.values())) if retry_data else 1.0
    if avg_network_retry == 0: avg_network_retry = 1.0

    avg_network_latency = np.mean(list(latency_data.values())) if latency_data else 1.0
    if avg_network_latency == 0: avg_network_latency = 1.0

    features_flat = []

    for ap_key in sorted_aps:
        cfg = config[ap_key]
        lookup_key = ap_key.upper() 
        
        # Config
        tx_power = cfg.get('power', 0) / MAX_POWER_DBM
        band_idx = 1.0 if str(cfg.get('band')) == '5' else 0.0
        width_idx = {"20":0, "40":1, "80":2, "160":3}.get(str(cfg.get('width')), 0) / 3.0
        
        try: freq = int(cfg.get('channel', "").split('_')[1])
        except: freq = BAND_LIMITS["2.4"]["min"]
        limits = BAND_LIMITS['5'] if band_idx == 1.0 else BAND_LIMITS['2.4']
        freq_norm = max(0.0, min(1.0, (freq - limits['min']) / (limits['max'] - limits['min'])))

        # Dynamic
        stats = tp_data.get(lookup_key, {"dl_tp": 0, "ul_tp": 0})
        dl_norm = min(1.0, stats['dl_tp'] / MAX_THROUGHPUT_MBPS)
        ul_norm = min(1.0, stats['ul_tp'] / MAX_THROUGHPUT_MBPS)
        
        raw_rssi = rssi_data.get(lookup_key, RSSI_MIN)
        rssi_norm = max(0.0, min(1.0, (raw_rssi - RSSI_MIN) / (RSSI_MAX - RSSI_MIN)))
        
        retry_norm = retry_data.get(lookup_key, 0.0)
        
        raw_lat = latency_data.get(lookup_key, 0.0)
        lat_norm = min(1.0, raw_lat / MAX_LATENCY_US)
        
        # Relative
        rel_tp = min(1.0, (stats['dl_tp'] + stats['ul_tp']) / total_network_tp)
        rel_retry = min(1.0, retry_norm / avg_network_retry)
        rel_lat = min(1.0, raw_lat / avg_network_latency)

        features_flat.extend([
            tx_power, band_idx, width_idx, freq_norm,
            dl_norm, ul_norm, rssi_norm, retry_norm, lat_norm,
            rel_tp, rel_retry, rel_lat
        ])

    return np.array(features_flat)

# --- 5. Main Execution ---

def generate_dataset(root_folder):
    all_vectors = []
    
    steps_folder = os.path.join(root_folder, 'steps')
    if not os.path.exists(steps_folder):
        raise FileNotFoundError(f"Could not find 'steps' folder in {root_folder}")

    subfolders = [f for f in os.listdir(steps_folder) if f.startswith('step_')]
    subfolders.sort()
    
    print(f"Processing {len(subfolders)} steps from {steps_folder}...")

    for step_name in tqdm(subfolders, desc="Generating Vectors"):
        subdir = os.path.join(steps_folder, step_name)
        
        json_path = os.path.join(subdir, 'ap_configs.json')
        tp_path = os.path.join(subdir, 'link.parquet')
        retry_path = os.path.join(subdir, 'backoff.parquet')
        rssi_path = os.path.join(subdir, 'radio.parquet')
        
        if os.path.exists(json_path):
            vector = get_observation_vector(json_path, tp_path, retry_path, rssi_path)
            all_vectors.append(vector)

    if all_vectors:
        output_path = os.path.join(root_folder, 'observation_space_with_reward.csv')
        # Header is False because array length depends on AP count
        pd.DataFrame(all_vectors).to_csv(output_path, index=False, header=False)
        print(f"\nSuccess! Saved to: {output_path}")
        print("Note: The last column of the CSV is the 'Step Reward'.")
    else:
        print("No vectors generated.")

if __name__ == "__main__":
    generate_dataset(DATASET_ROOT)