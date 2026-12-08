#!/usr/bin/env python3
"""
parallel_preprocess_netsim.py

Robust preprocessing for NetSim logs -> TGN Parquet.
- Handles single folder or parent directory with multiple scenarios.
- SAVES OUTPUT INSIDE THE INPUT FOLDER.
- RUNS IN PARALLEL on multiple CPU cores.

Usage:
  python parallel_preprocess_netsim.py --input_dir "Data/Train_Scenarios" --cores 8
"""

import argparse
import json
import sys
import multiprocessing as mp
from pathlib import Path
from collections import defaultdict
import numpy as np
import pandas as pd
import time

# ---------------- utilities ----------------

def choose_col(df, keys):
    if df is None: return None
    for k in keys:
        for c in df.columns:
            if k.lower() in c.lower(): return c
    return None

def find_time_col(df):
    for c in df.columns:
        if "time" in c.lower() or "timestamp" in c.lower(): return c
    return None

def to_seconds(series):
    s = pd.to_numeric(series, errors="coerce")
    if s.max() > 1000: return s / 1000.0
    return s

def sanitize(x):
    return str(x).strip()

def load_file_auto(path):
    if not path.exists(): return None
    try:
        if path.suffix == ".parquet": return pd.read_parquet(path)
        else: return pd.read_csv(path)
    except Exception: return None

# ---------------- CORE LOGIC (Worker Function) ----------------

def process_single_folder(inp_dir, args):
    """
    Worker function: Processes a single folder.
    Returns a status string to be printed by the main process.
    """
    try:
        # Define paths
        radio_f = inp_dir / args.radio
        link_f = inp_dir / args.link
        buffer_f = inp_dir / args.buffer
        app_f = inp_dir / args.app
        backoff_f = inp_dir / args.backoff

        # Load logs
        radio = load_file_auto(radio_f)
        link = load_file_auto(link_f)
        buffer_df = load_file_auto(buffer_f)
        app = load_file_auto(app_f)
        backoff = load_file_auto(backoff_f)

        if radio is None and link is None and buffer_df is None and app is None:
            return f"[SKIP] {inp_dir.name}: No valid logs found"

        # Normalize times
        dfs = [d for d in [radio, link, buffer_df, app, backoff] if d is not None]
        valid_dfs = []
        for df in dfs:
            tcol = find_time_col(df)
            if tcol:
                df["t_s"] = to_seconds(df[tcol])
                valid_dfs.append(df)
        
        if not valid_dfs:
            return f"[SKIP] {inp_dir.name}: Time normalization failed"

        # Global time bounds
        min_t = min(df["t_s"].min() for df in valid_dfs)
        max_t = max(df["t_s"].max() for df in valid_dfs)
        num_bins = 1 if max_t == min_t else int(np.ceil((max_t - min_t) / args.time_window))
        
        # Assign bins
        for df in valid_dfs:
            df["t_bin"] = ((df["t_s"] - min_t) / args.time_window).astype(int).clip(0, num_bins)

        # Identify Nodes
        node_candidates = set()
        for df in valid_dfs:
            for c in df.columns:
                if any(k in c.lower() for k in ("transmit","transmitter","source","sender","device name","node","receiver","dest")):
                    node_candidates.update(df[c].dropna().astype(str).unique().tolist())
        
        ap_nodes = sorted([n for n in node_candidates if "access" in n.lower() or "ap_" in n.lower() or "access_point" in n.lower()])
        sta_nodes = sorted([n for n in node_candidates if ("wireless" in n.lower()) or ("sta" in n.lower()) or ("station" in n.lower())])

        id_map = {}
        idx = 0
        for a in ap_nodes: id_map[a] = idx; idx += 1
        for s in sta_nodes: 
            if s not in id_map: id_map[s] = idx; idx += 1
        for n in sorted(node_candidates):
            if n not in id_map: id_map[n] = idx; idx += 1

        with open(inp_dir / "id_map.json", "w") as f:
            json.dump(id_map, f, indent=2)

        # Columns
        radio_tx = choose_col(radio, ["transmitter", "tx", "sender", "source"]) 
        radio_rx = choose_col(radio, ["receiver", "rx", "dest", "to"]) 
        col_rssi = choose_col(radio, ["rx_power", "rssi"]) 
        col_interf = choose_col(radio, ["interference", "interf"]) 

        link_tx = choose_col(link, ["transmitter", "tx", "source", "from"]) 
        link_rx = choose_col(link, ["receiver", "rx", "dest", "to"]) 
        col_phy_out = choose_col(link, ["physical out", "phy out"]) 
        col_phy_in  = choose_col(link, ["physical in", "phy in"]) 
        col_link_thr = choose_col(link, ["throughput", "throughput(mbps)"]) 

        buf_node = choose_col(buffer_df, ["device name", "node", "device"]) 
        buf_size = choose_col(buffer_df, ["occupied buffer", "buffer size", "occupied"]) 

        app_src = choose_col(app, ["source", "src", "transmitter"]) 
        app_dst = choose_col(app, ["destination", "dest", "receiver"]) 
        app_thr = choose_col(app, ["throughput", "throughput(mbps)"]) 
        app_size = choose_col(app, ["size", "bytes", "packet size"]) 

        backoff_tx = choose_col(backoff, ["transmitter", "tx", "source"]) 
        backoff_rx = choose_col(backoff, ["receiver", "rx", "dest"]) 
        backoff_retry_col = choose_col(backoff, ["retry", "retransmit", "attempt"]) 

        # Containers
        node_stats = defaultdict(lambda: defaultdict(float))
        node_arrays = defaultdict(lambda: defaultdict(list))
        edge_stats = defaultdict(lambda: defaultdict(float))
        edge_arrays = defaultdict(lambda: defaultdict(list))

        # Processing
        if buffer_df is not None and buf_node and buf_size:
            for _, r in buffer_df.iterrows():
                n = sanitize(r[buf_node])
                if n in id_map:
                    try: node_arrays[(n, int(r["t_bin"]))]["buffer"].append(float(r[buf_size]))
                    except: pass

        if app is not None:
            for _, r in app.iterrows():
                b = int(r["t_bin"])
                bytes_val = 0.0
                if app_thr:
                    try: bytes_val = (float(r[app_thr]) * 1e6 * args.time_window) / 8.0
                    except: pass
                elif app_size:
                    try: bytes_val = float(r[app_size])
                    except: pass
                
                if app_src and sanitize(r[app_src]) in id_map: node_stats[(sanitize(r[app_src]), b)]["app_bytes"] += bytes_val
                if app_dst and sanitize(r[app_dst]) in id_map: node_stats[(sanitize(r[app_dst]), b)]["app_bytes"] += bytes_val

        if link is not None:
            for _, r in link.iterrows():
                b = int(r["t_bin"])
                src = sanitize(r[link_tx]) if link_tx else ""
                dst = sanitize(r[link_rx]) if link_rx else ""
                if src not in id_map or dst not in id_map: continue
                airtime = 0.0
                if col_phy_out and col_phy_in:
                    try: airtime = max(0.0, (float(r[col_phy_in]) - float(r[col_phy_out])) / 1000.0)
                    except: pass
                elif col_link_thr:
                    try: 
                        if float(r[col_link_thr]) > 0: airtime = args.time_window
                    except: pass
                
                edge_stats[(src, dst, b)]["tx_count"] += 1
                edge_stats[(src, dst, b)]["airtime"] += airtime
                node_stats[(src, b)]["tx_count"] += 1
                node_stats[(dst, b)]["rx_count"] += 1
                node_stats[(src, b)]["airtime"] += airtime
                node_stats[(dst, b)]["airtime"] += airtime

        if radio is not None and radio_tx and radio_rx:
            for _, r in radio.iterrows():
                b = int(r["t_bin"])
                tx, rx = sanitize(r[radio_tx]), sanitize(r[radio_rx])
                if tx not in id_map or rx not in id_map: continue
                if col_rssi:
                    try:
                        v = float(r[col_rssi])
                        edge_arrays[(tx, rx, b)]["rssi"].append(v)
                        node_arrays[(rx, b)]["rssi"].append(v)
                    except: pass
                if col_interf:
                    try: edge_arrays[(tx, rx, b)]["interf"].append(float(r[col_interf]))
                    except: pass

        # Backoff
        retry_map = defaultdict(lambda: [0, 0])
        if backoff is not None and backoff_tx and backoff_rx:
             for _, r in backoff.iterrows():
                 b = int(r["t_bin"])
                 k = (sanitize(r[backoff_tx]), sanitize(r[backoff_rx]), b)
                 retry_map[k][0] += 1
                 if backoff_retry_col and float(r[backoff_retry_col]) > 0: retry_map[k][1] += 1
        elif backoff is not None:
            dev_col = choose_col(backoff, ["device", "node"])
            retry_col = choose_col(backoff, ["retry"])
            if dev_col and retry_col:
                for _, r in backoff.iterrows():
                    if sanitize(r[dev_col]) in id_map:
                        k = (sanitize(r[dev_col]), None, int(r["t_bin"]))
                        retry_map[k][0] += 1
                        retry_map[k][1] += float(r[retry_col]) if pd.notna(r[retry_col]) else 0.0

        # Pre-index AP Edges
        ap_edges_by_bin = defaultdict(list)
        for (src, dst, b), st in edge_stats.items():
            src_is_ap = ("access" in src.lower()) or ("ap_" in src.lower())
            dst_is_ap = ("access" in dst.lower()) or ("ap_" in dst.lower())
            if src_is_ap and not dst_is_ap: ap_edges_by_bin[b].append((src, dst))
            elif dst_is_ap and not src_is_ap: ap_edges_by_bin[b].append((dst, src))

        # Build Rows
        rows = []
        bins = range(num_bins + 1)
        
        for n, nid in id_map.items():
            is_ap = ("access" in n.lower()) or ("ap_" in n.lower())
            is_sta = ("wireless" in n.lower()) or ("sta" in n.lower())
            for b in bins:
                st = node_stats[(n,b)]
                arr = node_arrays[(n,b)]
                
                ap_clients, ap_total_thr, ap_rssi_list = 0, 0.0, []
                if is_ap:
                    for (ap, sta) in ap_edges_by_bin.get(b, []):
                        if ap == n:
                            ap_clients += 1
                            s_bytes = node_stats[(sta, b)].get("app_bytes", 0.0)
                            ap_total_thr += (s_bytes * 8) / (args.time_window * 1e6) if args.time_window > 0 else 0.0
                            ap_rssi_list += edge_arrays.get((sta, ap, b), {}).get("rssi", [])
                
                rows.append({
                    "src": nid, "dst": -1, "timestamp": b * args.time_window,
                    "ap_buffer": float(np.mean(arr["buffer"])) if (is_ap and arr["buffer"]) else 0.0,
                    "ap_total_throughput_mbps": ap_total_thr if is_ap else 0.0,
                    "ap_num_clients": ap_clients if is_ap else 0,
                    "ap_airtime_fraction": st.get("airtime", 0.0) / args.time_window if (is_ap and args.time_window > 0) else 0.0,
                    "ap_avg_rssi_clients": float(np.mean(ap_rssi_list)) if (is_ap and ap_rssi_list) else 0.0,
                    "sta_buffer": float(np.mean(arr["buffer"])) if (is_sta and arr["buffer"]) else 0.0,
                    "sta_rssi_at_ap": float(np.mean(arr["rssi"])) if (is_sta and arr["rssi"]) else 0.0,
                    "sta_tx_count": st.get("tx_count", 0.0) if is_sta else 0.0,
                    "sta_rx_count": st.get("rx_count", 0.0) if is_sta else 0.0,
                    "sta_app_load_mbps": (st.get("app_bytes", 0.0) * 8) / (args.time_window * 1e6) if (is_sta and args.time_window > 0) else 0.0,
                })

        for (src, dst, b), st in edge_stats.items():
            if src not in id_map or dst not in id_map: continue
            txc, rxc = int(st.get("tx_count", 0)), int(st.get("rx_count", 0))
            if rxc == 0: rxc = txc # fallback
            
            att, ret = 0, 0
            if (src, dst, b) in retry_map: att, ret = retry_map[(src, dst, b)]
            elif (src, None, b) in retry_map: att, ret = retry_map[(src, None, b)]

            rssi_l = edge_arrays[(src,dst,b)]["rssi"]
            interf_l = edge_arrays[(src,dst,b)]["interf"]

            rows.append({
                "src": id_map[src], "dst": id_map[dst], "timestamp": b * args.time_window,
                "edge_rssi_sta_at_ap": float(np.mean(rssi_l)) if rssi_l else 0.0,
                "edge_interference_at_ap": float(np.mean(interf_l)) if interf_l else 0.0,
                "edge_tx_count": txc,
                "edge_rx_count": rxc,
                "edge_per_estimated": (1.0 - (rxc/txc)) if (txc > 0 and rxc < txc) else 0.0,
                "edge_airtime_fraction": float(st.get("airtime", 0.0)) / args.time_window if args.time_window>0 else 0.0,
                "edge_retry_events": ret,
                "edge_retry_rate": float(ret/att) if att > 0 else 0.0
            })

        # Save
        df_out = pd.DataFrame(rows).fillna(0.0)
        desired_cols = [
            "src","dst","timestamp",
            "ap_buffer","ap_total_throughput_mbps","ap_num_clients","ap_airtime_fraction","ap_avg_rssi_clients",
            "sta_buffer","sta_rssi_at_ap","sta_tx_count","sta_rx_count","sta_app_load_mbps",
            "edge_rssi_sta_at_ap","edge_interference_at_ap","edge_tx_count","edge_rx_count","edge_per_estimated","edge_airtime_fraction",
            "edge_retry_events","edge_retry_rate"
        ]
        # Fill missing cols
        for c in desired_cols: 
            if c not in df_out.columns: df_out[c] = 0.0
        
        out_path = inp_dir / args.output
        df_out[desired_cols].sort_values("timestamp").to_parquet(out_path, index=False)
        
        return f"[DONE] {inp_dir.name} -> {len(df_out)} rows"

    except Exception as e:
        return f"[ERROR] {inp_dir.name}: {str(e)}"

# ---------------- MAIN ----------------

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input_dir", default="D:\RL_dataset_raw\Ashish_3620\steps", help="Parent dir (with scenarios) OR single scenario dir")
    # p.add_argument("--input_dir", required=True, help="Parent dir or Single Scenario dir")
    p.add_argument("--cores", type=int, default=mp.cpu_count(), help="Number of cores (default: all)")
    p.add_argument("--time_window", type=float, default=1.0)
    p.add_argument("--output", default="dataset.parquet", help="Filename for output inside each folder")
    # File overrides
    p.add_argument("--radio", default="radio.parquet")
    p.add_argument("--link", default="link.parquet")
    p.add_argument("--buffer", default="buffer.parquet")
    p.add_argument("--app", default="app_flow.parquet")
    p.add_argument("--backoff", default="backoff.parquet")
    args = p.parse_args()

    root_in = Path(args.input_dir)
    
    # Check if input is a single scenario or parent folder
    is_direct = (root_in / args.radio).exists() or (root_in / args.link).exists()

    if is_direct:
        print(f"Single scenario detected. Running sequentially on 1 core...")
        print(process_single_folder(root_in, args))
    else:
        # Parent folder mode
        subdirs = [d for d in root_in.iterdir() if d.is_dir()]
        
        # Filter for valid subdirs (must contain logs)
        tasks = []
        for sub in subdirs:
            if (sub / args.radio).exists() or (sub / args.link).exists():
                tasks.append((sub, args))
            else:
                print(f"[SKIP] {sub.name} (no logs)")

        print(f"--- Starting Parallel Processing ---")
        print(f"Found {len(tasks)} scenarios. Using {args.cores} cores.")
        
        start_time = time.time()
        
        # Use starmap to unpack arguments (sub, args) automatically
        with mp.Pool(processes=args.cores) as pool:
            for result in pool.starmap(process_single_folder, tasks):
                print(result)

        print(f"--- All Done in {time.time() - start_time:.2f} seconds ---")

if __name__ == "__main__":
    main()

