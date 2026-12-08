from __future__ import annotations
import pandas as pd
import numpy as np
import re
import os
from .helpers import is_client

def _get_topology_maps(cwnd_df: pd.DataFrame) -> tuple[dict, dict]:
    """
    Internal helper to build:
    1. ID -> Name map (for parsing TCP.log)
    2. Client -> Peer map (identifying who the client is talking to)
    """
    id_to_name = {}
    client_to_peer = {}

    # Clean column names (strip whitespace)
    cwnd_df.columns = [c.strip() for c in cwnd_df.columns]

    # 1. Map IDs to Names
    if 'Source ID' in cwnd_df.columns and 'Source Device Name' in cwnd_df.columns:
        for _, row in cwnd_df[['Source ID', 'Source Device Name']].drop_duplicates().iterrows():
            id_to_name[str(row['Source ID'])] = row['Source Device Name']
            
    if 'Destination ID' in cwnd_df.columns and 'Destination Device Name' in cwnd_df.columns:
        for _, row in cwnd_df[['Destination ID', 'Destination Device Name']].drop_duplicates().iterrows():
            id_to_name[str(row['Destination ID'])] = row['Destination Device Name']

    # 2. Map Client -> Peer pairs
    cols = ['Source Device Name', 'Destination Device Name']
    if set(cols).issubset(cwnd_df.columns):
        pairs = cwnd_df[cols].drop_duplicates()
        for _, row in pairs.iterrows():
            src, dst = row['Source Device Name'], row['Destination Device Name']
            
            if is_client(src):
                client_to_peer[src] = dst
            elif is_client(dst):
                client_to_peer[dst] = src
                
    return id_to_name, client_to_peer

def tcp_loss_variance(cwnd_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates the variance of inter-loss times for each Client flow.
    """
    cwnd_df.columns = [c.strip() for c in cwnd_df.columns]
    
    req = {'Source Device Name', 'Destination Device Name', 'Sender Window Size(Bytes)', 'Time (Microseconds)'}
    missing = req - set(cwnd_df.columns)
    if missing:
        print(f"[WARN] Congestion Log missing columns: {missing}")
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    results = []
    grouped = cwnd_df.groupby(['Source Device Name', 'Destination Device Name'])

    for (src, dst), flow_data in grouped:
        if is_client(src):
            client, peer = src, dst
        elif is_client(dst):
            client, peer = dst, src
        else:
            continue 

        flow_data = flow_data.sort_values('Time (Microseconds)')
        flow_data['prev_window'] = flow_data['Sender Window Size(Bytes)'].shift(1)
        drops = flow_data[flow_data['Sender Window Size(Bytes)'] < flow_data['prev_window']]

        if len(drops) < 2:
            variance = 0.0
        else:
            drop_times = drops['Time (Microseconds)'].values
            variance = np.var(np.diff(drop_times))

        results.append({
            "Metric": "tcp_loss_variance",
            "AP": peer,
            "Client": client,
            "Value": variance
        })

    if not results:
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    return pd.DataFrame(results)

def tcp_rtt(tcp_log_path: str, cwnd_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates average TCP RTT (derived from RTO) for each Client.
    Uses a STATE MACHINE to parse multi-line log entries.
    """
    if not os.path.exists(tcp_log_path):
        print(f"[WARN] TCP log not found at {tcp_log_path}")
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    # Build maps
    id_to_name, client_to_peer = _get_topology_maps(cwnd_df)
    
    if not id_to_name:
        print("[WARN] ID mapping is empty. Check Congestion Log loading.")

    rto_data = {}
    
    # REGEX 1: Detect the header line "Device 5, Time..."
    device_header_pattern = re.compile(r"^Device (\d+),")
    
    # REGEX 2: Detect the value line "New RTO = ..."
    rto_value_pattern = re.compile(r"New RTO = ([\d\.]+)")

    current_device_id = None

    try:
        with open(tcp_log_path, 'r') as f:
            for line in f:
                line = line.strip()
                
                # Check 1: Is this a header line? (Update State)
                header_match = device_header_pattern.search(line)
                if header_match:
                    current_device_id = header_match.group(1)
                    continue # Move to next line

                # Check 2: Is this an RTO line? (Use State)
                rto_match = rto_value_pattern.search(line)
                if rto_match and current_device_id:
                    rto_val = float(rto_match.group(1))
                    
                    if current_device_id not in rto_data:
                        rto_data[current_device_id] = []
                    rto_data[current_device_id].append(rto_val)

    except Exception as e:
        print(f"[ERROR] Failed to read TCP log: {e}")
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    results = []
    for dev_id, rtos in rto_data.items():
        client_name = id_to_name.get(dev_id)
        
        # Only process if it is a Client
        if client_name and is_client(client_name):
            peer_name = client_to_peer.get(client_name, "Unknown_Peer")
            avg_rto = np.mean(rtos)
            
            results.append({
                "Metric": "tcp_rtt",
                "AP": peer_name,
                "Client": client_name,
                "Value": round(avg_rto, 2)
            })

    if not results:
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    return pd.DataFrame(results)