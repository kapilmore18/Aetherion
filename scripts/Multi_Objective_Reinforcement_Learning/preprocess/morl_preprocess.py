import os
import glob
import json
import numpy as np
import pandas as pd
import torch
# --- CONSTANTS ---
MAX_THROUGHPUT_MBPS = 20.0   
MAX_POWER_DBM = 100.0
RSSI_MIN = -95.0
RSSI_MAX = -30.0
MAX_LATENCY_US = 20000.0 

BAND_LIMITS = {
    "2.4": {"min": 2412, "max": 2472},
    "5":   {"min": 5180, "max": 5825}
}

DATA_ROOT = r"--AddYourDatasetPathHere--" 
OUTPUT_FILE = "MODEL_PATH.pt"

# Dummy paths for env initialization
CONFIG_PATH = r"---"
IOPATH = r"----"
APP_PATH = r"---"
LICENSE_PATH = r"----"

def get_throughput_metrics(ap_names,df):
    pid_col = 'Packet Id' if 'Packet Id' in df.columns else 'PacketId'
    if pid_col not in df.columns: return {}
    
    data_df = df[df[pid_col] != 0].copy()
    if data_df.empty: return {}

    metrics = {}
    
    for ap in ap_names:
        ap = ap.upper() 
        dl_rows = data_df[data_df['Transmitter'] == ap]
        tp_col = 'Throughput(Mbps)' if 'Throughput(Mbps)' in data_df.columns else 'Throughput (Mbps)'
        dl_tp = dl_rows[tp_col].mean() if not dl_rows.empty else 0.0
        
        ul_rows = data_df[data_df['Receiver'] == ap]
        ul_tp = ul_rows[tp_col].mean() if not ul_rows.empty else 0.0
        # print(f"AP: {ap}, DL_TP: {dl_tp}, UL_TP: {ul_tp}")
        metrics[ap] = {"dl_tp": dl_tp, "ul_tp": ul_tp}
    return metrics

def get_retry_metrics(ap_names,df):
    pid_col = 'Packet Id' if 'Packet Id' in df.columns else 'PacketId'
    if pid_col not in df.columns: return {}

    data_df = df[df[pid_col] != 0].copy()
    metrics = {}
    
    for ap in ap_names:
        ap = ap.upper() 
        ap_rows = data_df[data_df['Device Name'] == ap]
        if not ap_rows.empty:
            retry_count = len(ap_rows[ap_rows['RetryCount'] > 0])
            metrics[ap] = (retry_count / len(ap_rows)) * 100.0
        else:
            metrics[ap] = 0.0
        # print(f"AP: {ap}, Retry Rate: {metrics[ap]}")
    return metrics

def get_latency_metrics(backoff_df, link_df):

    pid_col = 'Packet Id' if 'Packet Id' in backoff_df.columns else 'PacketId'
    packet_latency = backoff_df.groupby(["Device Name", pid_col])["BackOffTime"].sum().reset_index()

    link_dl = link_df[
        (link_df["Transmitter"].astype(str).str.upper().str.startswith("ACCESS_POINT")) & 
        (link_df["Receiver"].astype(str).str.upper().str.startswith("WIRELESS_NODE"))
    ].copy()
    
    if link_dl.empty: return {}

    mapping = link_dl.groupby(["Receiver", "Transmitter"]).size().reset_index(name="cnt")
    mapping = mapping.sort_values("cnt", ascending=False).drop_duplicates("Receiver")
    mapping = mapping[["Receiver", "Transmitter"]].rename(
        columns={"Receiver": "Device Name", "Transmitter": "AP"}
    )

    merged = pd.merge(packet_latency, mapping, on="Device Name", how="inner")
    if merged.empty: return {}

    metrics = {}
    per_ap_p95 = merged.groupby("AP")["BackOffTime"].quantile(0.95).reset_index()
    for _, row in per_ap_p95.iterrows():
        metrics[row["AP"]] = row["BackOffTime"]
        # print(f"AP: {row['AP']}, P95 Latency: {row['BackOffTime']}")
    return metrics

def get_rssi_metrics(df):
    metrics = {}
    all_transmitters = df['Transmitter Name'].unique()
    ap_names = [n for n in all_transmitters if isinstance(n, str) and 'ACCESS_POINT' in n.upper()]
    
    for ap in ap_names:
        ap = ap.upper() 
        ap_rows = df[df['Transmitter Name'] == ap]
        if not ap_rows.empty and 'Rx_Power(dBm)' in ap_rows.columns:
            metrics[ap] = ap_rows['Rx_Power(dBm)'].mean()
        else:
            metrics[ap] = RSSI_MIN 
        # print(f"AP: {ap}, Avg RSSI: {metrics[ap]}")
    return metrics

def get_adjacency_from_logs(radio_df, link_df, ap_configs, sorted_aps):
    num_aps = len(sorted_aps)
    adj = np.eye(num_aps, dtype=np.float32)
    # ap_idx_map = {name: i for i, name in enumerate(sorted_aps)}
    INTERFERENCE_THRESHOLD = -70.0  # dBm
    interactions = set()
    if 'Transmitter Name' in radio_df.columns and 'Receiver Name' in radio_df.columns:
        mask = (radio_df['Transmitter Name'].isin(sorted_aps)) & \
               (radio_df['Receiver Name'].isin(sorted_aps)) & \
               (radio_df['Rx_Power(dBm)'] > INTERFERENCE_THRESHOLD)
        
        radio_pairs = radio_df.loc[mask, ['Transmitter Name', 'Receiver Name']].values
        for tx, rx in radio_pairs:
            interactions.add((tx, rx))
            interactions.add((rx, tx)) # Interference is mutual

    if 'Transmitter' in link_df.columns and 'Receiver' in link_df.columns:
        mask_link = (link_df['Transmitter'].isin(sorted_aps)) & \
                    (link_df['Receiver'].isin(sorted_aps))
        
        link_pairs = link_df.loc[mask_link, ['Transmitter', 'Receiver']].values
        for tx, rx in link_pairs:
            interactions.add((tx, rx))
            interactions.add((rx, tx))

    # --- 3. BUILD MATRIX ---
    for i, name_a in enumerate(sorted_aps):
        for j, name_b in enumerate(sorted_aps):
            if i == j: continue
            
            # Condition 1: Do they physically see each other?
            is_visible = (name_a, name_b) in interactions

            ch_str_a = str(ap_configs[name_a].get('channel', '1'))
            ch_a = int(ch_str_a.split('_')[0]) if '_' in ch_str_a else int(ch_str_a)
            
            ch_str_b = str(ap_configs[name_b].get('channel', '1'))
            ch_b = int(ch_str_b.split('_')[0]) if '_' in ch_str_b else int(ch_str_b)
            
            is_overlapping = 1.0 if abs(ch_a - ch_b) < 3 else 0.0
            if is_visible and is_overlapping:
                adj[i, j] = 1.0
                
    return adj.flatten()


def process_step_folder(folder):
    config_path = os.path.join(folder, "ap_configs.json")
    action_path = os.path.join(folder, "action.npy")

    if not os.path.exists(config_path) or not os.path.exists(action_path):
        return None

    with open(config_path, 'r') as f:
        ap_configs = json.load(f)
    
    sorted_aps = sorted(ap_configs.keys())
    action = np.load(action_path)

    try:
        link_df = pd.read_parquet(os.path.join(folder, "link.parquet"))
        backoff_df = pd.read_parquet(os.path.join(folder, "backoff.parquet"))
        radio_df = pd.read_parquet(os.path.join(folder, "radio.parquet"))
        # app_df = pd.read_parquet(os.path.join(folder, "app_flow.parquet"))
        # buffer_df = pd.read_parquet(os.path.join(folder, "buffer.parquet"))
    except:
        print(f"   -> Parquet read error in {os.path.basename(folder)}")
        return None

    # --- PASS 1: GATHER RAW METRICS FOR TOTALS ---
    ap_metrics = {}
    total_network_tp = 0.0
    total_network_retry = 0.0
    total_network_latency = 0.0
    active_aps_count = len(sorted_aps)

    tp = get_throughput_metrics(sorted_aps,link_df) # Return dl_tp , ul_tp
    ret = get_retry_metrics(sorted_aps,backoff_df)  # Return Retry_Rate
    lat = get_latency_metrics(backoff_df,link_df)
    ri = get_rssi_metrics(radio_df)
    for ap_name in sorted_aps:
        ap_key = ap_name
        ap_name = ap_name.upper()
        dl_tp = float(tp.get(ap_name, {}).get("dl_tp"))
        ul_tp = float(tp.get(ap_name, {}).get("ul_tp"))
        retry = ret.get(ap_name, -1.0)
        latency = lat.get(ap_name, -1.0)
        rssi = ri.get(ap_name, RSSI_MIN)
        ap_metrics[ap_key] = {
            "dl_tp": dl_tp, "ul_tp": ul_tp, "retry": retry, 
            "latency": latency, "rssi": rssi
        }
        total_network_tp += (dl_tp + ul_tp)
        total_network_retry += retry
        total_network_latency += latency

    total_network_tp = max(total_network_tp, 1e-6)
    avg_network_retry = total_network_retry / active_aps_count
    avg_network_retry = max(avg_network_retry, 1e-6)
    avg_network_latency = total_network_latency / active_aps_count
    avg_network_latency = max(avg_network_latency, 1e-6)

    # --- PASS 2: GENERATE 12 FEATURES PER AP ---
    obs_list = []
    rewards_matrix = []  # <--- NEW: Init this list before the loop

    for ap_name in sorted_aps:
        cfg = ap_configs.get(ap_name, {})
        stats = ap_metrics[ap_name]

        # 1. Config Features----------------------5 features + 3 relative
        tx_power = cfg.get('power', 20) / MAX_POWER_DBM
        band_idx = 1.0 if str(cfg.get('band', '2.4')) == '5' else 0.0
        raw_width = float(cfg.get('width', 20))
        width_idx = float(np.log2(max(raw_width, 20.0) / 20.0) / 3.0)
        
        try: 
            ch_str = str(cfg.get('channel'))
            if '_' in ch_str: freq = int(ch_str.split('_')[1])
            else: freq = int(ch_str)
        except: 
            freq = BAND_LIMITS["2.4"]["min"]
        
        limits = BAND_LIMITS['5'] if band_idx == 1.0 else BAND_LIMITS['2.4']
        freq_norm = max(0.0, min(1.0, (freq - limits['min']) / (limits['max'] - limits['min'])))

        # 2. Dynamic Features -----------------------5 features
        dl_norm =  stats['dl_tp'] / MAX_THROUGHPUT_MBPS   #1
        ul_norm = stats['ul_tp'] / MAX_THROUGHPUT_MBPS  #2

        raw_rssi = stats['rssi']
        rssi_norm = (raw_rssi - RSSI_MIN) / (RSSI_MAX - RSSI_MIN) #3
        
        retry_norm = stats['retry'] / 100.0 #4

        raw_lat = stats['latency']
        lat_norm = min(1.0, raw_lat / MAX_LATENCY_US) #5
        
        # 3. Relative Features ---------------------3 features
        rel_tp = min(1.0, (stats['dl_tp'] + stats['ul_tp']) / total_network_tp) 
        rel_retry = min(1.0, stats['retry'] / avg_network_retry) if avg_network_retry > 1e-5 else 0.0
        rel_lat = min(1.0, raw_lat / avg_network_latency) if avg_network_latency > 1e-5 else 0.0
        
        obs_list.extend([
            tx_power, band_idx, width_idx, freq_norm,
            dl_norm, ul_norm, rssi_norm, retry_norm, lat_norm,
            rel_tp, rel_retry, rel_lat
        ])

        obj_tput = np.log1p(dl_norm * 10.0) 
        obj_lat = lat_norm 
        obj_retry = retry_norm
        rewards_matrix.append([obj_tput, obj_lat, obj_retry])

    adj_flat = get_adjacency_from_logs(radio_df, link_df, ap_configs, sorted_aps)
    # print(adj_flat)
    full_obs = np.concatenate([np.array(obs_list), adj_flat]).astype(np.float32)
    rewards_flatten = np.array(rewards_matrix, dtype=np.float32).flatten()
    return full_obs, action, rewards_flatten

import tqdm
if __name__ == "__main__":

    all_obs = []
    all_actions = []
    all_rewards_vec = []
    step_folders = sorted(glob.glob(os.path.join(DATA_ROOT, "step_*")))
    print(f"Found {len(step_folders)} step folders in {DATA_ROOT}")

    for i, folder in enumerate(tqdm.tqdm(step_folders)):
        result = process_step_folder(folder)
    
        if result is not None:
            obs, act, r_vec = result
            all_obs.append(obs)
            all_actions.append(act)
            all_rewards_vec.append(r_vec)
        if (i+1) % 50 == 0:
            print(f"Processed {i+1} folders...")
    data_dict = {
        "observations": torch.tensor(np.array(all_obs), dtype=torch.float32),
        "actions": torch.tensor(np.array(all_actions), dtype=torch.float32),
        "rewards_vec": torch.tensor(np.array(all_rewards_vec), dtype=torch.float32),
    }
    
    torch.save(data_dict, OUTPUT_FILE)
    print(f"\nDone. Saved {len(all_obs)} samples to {OUTPUT_FILE}")
    print("New Feature Vector Size per AP is: 12")