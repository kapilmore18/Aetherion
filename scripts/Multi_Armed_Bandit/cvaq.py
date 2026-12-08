import os
import re
import pandas as pd
import numpy as np
from collections import defaultdict
import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ============================================================
# CONFIGURATION
# ============================================================
INPUT_DIR = r"./"  # give the netsim file directory here
OUTPUT_FOLDER = os.path.join(INPUT_DIR, "merged_outputs_per_AP")

# Log file from MAB script to read
MAB_LOG_FILE = 'ucb_all_time_log.csv'

NOISE_FLOOR_DBM = -95.0
PROCESS_COOLDOWN = 3.0
TARGET_CHANNELS = [
    # 2.4 GHz
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13,
    
    # 5 GHz (UNII-1)
    36, 40, 44, 48,
    
    # 5 GHz (UNII-2A - DFS)
    52, 56, 60, 64,
    
    # 5 GHz (UNII-2C - DFS)
    100, 104, 108, 112, 116, 120, 124, 128, 132, 136, 140, 144,
    
    # 5 GHz (UNII-3)
    149, 153, 157, 161, 165
]

# Fixed time delta (seconds) for calculations
FIXED_MEAN_DELTA_S = 0.005
# ============================================================

# ============================================================
# HELPER: Get Last Timestamp
# ============================================================
def get_last_log_timestamp(log_file, ts_column='Timestamp'):
    """
    Reads a log file and returns the last timestamp value.
    Returns 0 if the file is empty or doesn't exist.
    """
    try:
        if not os.path.exists(log_file):
            return 0
        
        # Read only the header and the last few rows to be efficient
        with open(log_file, 'r') as f:
            header = f.readline().strip().split(',')
            
        # If header exists but file is otherwise empty
        df_log = pd.read_csv(log_file)
        
        if df_log.empty:
            return 0
            
        last_ts = pd.to_numeric(df_log[ts_column]).iloc[-1]
        return last_ts
    
    except Exception as e:
        # print(f"Debug: Could not get last timestamp from {log_file}: {e}")
        return 0

# ============================================================
# HELPER: Get Last Cumulative Busy/Idle Metrics (NEW)
# ============================================================
def get_last_cumulative_metrics(log_file, channels):
    """
    Reads the last row of the persistent log to get the running totals
    of busy and idle times for all channels.
    
    Returns: A dictionary { 'ch1_busy_time_s': 12.5, 'ch1_idle_time_s': 4.0, ... }
    """
    metrics = {}
    # Initialize all to 0.0
    for ch in channels:
        metrics[f'ch{ch}_busy_time_s'] = 0.0
        metrics[f'ch{ch}_idle_time_s'] = 0.0

    if not os.path.exists(log_file):
        return metrics

    try:
        # Read just the last row to be fast
        df = pd.read_csv(log_file)
        if df.empty:
            return metrics
        
        last_row = df.iloc[-1]
        
        for col in metrics.keys():
            if col in last_row:
                metrics[col] = float(last_row[col])
                
        return metrics
    except Exception as e:
        print(f"WARN: Could not read previous metrics from {log_file}: {e}")
        return metrics

# ============================================================
# HELPER: Read MAB Log
# ============================================================
def get_last_mab_decision(log_file):
    """
    Tries to read the last row of the MAB log file to get the
    last selected 'tx' and 'additional_tx' channels.
    """
    default_tx = 1
    default_addl_tx = 7
    try:
        if not os.path.exists(log_file):
            return default_tx, default_addl_tx
        
        df = pd.read_csv(log_file)
        
        if df.empty:
            return default_tx, default_addl_tx
        
        if 'tx' not in df.columns or 'additional_tx' not in df.columns:
            print(f"WARN: MAB log '{log_file}' missing 'tx' or 'additional_tx' columns. Using defaults.")
            return default_tx, default_addl_tx
            
        last_row = df.iloc[-1]
        tx = last_row['tx']
        addl_tx = last_row['ucb_selected_channel']
        
        return tx, addl_tx
    
    except pd.errors.EmptyDataError:
        return default_tx, default_addl_tx
    except Exception:
        return default_tx, default_addl_tx

# ============================================================
# UPDATED HELPER: Load Node CSV (Supports Indian 5GHz Channels)
# ============================================================
def load_node_csv(filepath):
    df = pd.read_csv(filepath)
    df.columns = [c.strip() for c in df.columns]

    ts_col = next((c for c in df.columns if re.search(r"time|timestamp", c, re.IGNORECASE)), None)
    if not ts_col:
        raise KeyError(f"No timestamp column found in {filepath}")
    df = df.rename(columns={ts_col: "Timestamp"})

    filename = os.path.basename(filepath)
    
    # Extract Frequency from filename (e.g., Access_Point_1_5260MHz.csv)
    mhz_match = re.search(r"_(\d+)MHz", filename, re.IGNORECASE)
    if not mhz_match:
        mhz_match = re.search(r"_(\d+)_MHz", filename, re.IGNORECASE)
    if not mhz_match:
        raise ValueError(f"Could not find MHz info in filename: {filename}")
    
    freq_mhz = int(mhz_match.group(1))

    # --- UPDATED: Indian Channel Mapping (2.4 GHz & 5 GHz) ---
    freq_map = {
        # 2.4 GHz Band
        2412: 1, 2417: 2, 2422: 3, 2427: 4, 2432: 5, 2437: 6,
        2442: 7, 2447: 8, 2452: 9, 2457: 10, 2462: 11,
        2467: 12, 2472: 13,
        
        # 5 GHz Band (UNII-1)
        5180: 36, 5200: 40, 5220: 44, 5240: 48,
        
        # 5 GHz Band (UNII-2A - DFS)
        5260: 52, 5280: 56, 5300: 60, 5320: 64,
        
        # 5 GHz Band (UNII-2C - DFS)
        5500: 100, 5520: 104, 5540: 108, 5560: 112, 5580: 116,
        5600: 120, 5620: 124, 5640: 128, 5660: 132, 5680: 136,
        5700: 140, 5720: 144,
        
        # 5 GHz Band (UNII-3)
        5745: 149, 5765: 153, 5785: 157, 5805: 161, 5825: 165
    }

    channel = freq_map.get(freq_mhz, freq_mhz) # Default to freq if not in map

    i_col = next((c for c in df.columns if c.lower() == 'real' or c.lower() == 'i'), None)
    q_col = next((c for c in df.columns if c.lower() == 'imag' or c.lower() == 'q'), None)

    if i_col and q_col:
        eps = np.finfo(float).eps
        power_mW = df[i_col]**2 + df[q_col]**2
        rssi_col_name = f"ch{channel}_rssi"
        snr_col_name = f"ch{channel}_snr"
        df[rssi_col_name] = 10 * np.log10(power_mW + eps)
        df[snr_col_name] = df[rssi_col_name] - NOISE_FLOOR_DBM
        keep_cols = ["Timestamp", rssi_col_name, snr_col_name]
        return df[keep_cols], channel

    rssi_col_check = next((c for c in df.columns if "rssi" in c.lower()), None)
    snr_col_check = next((c for c in df.columns if "snr" in c.lower()), None)

    if rssi_col_check and snr_col_check:
       rename_map = {
           rssi_col_check: f"ch{channel}_rssi",
           snr_col_check: f"ch{channel}_snr"
       }
       df = df.rename(columns=rename_map)
       keep_cols = ["Timestamp", f"ch{channel}_rssi", f"ch{channel}_snr"]
       return df[keep_cols], channel
    
    elif rssi_col_check:
       rssi_col_name = f"ch{channel}_rssi"
       snr_col_name = f"ch{channel}_snr"
       rename_map = { rssi_col_check: rssi_col_name }
       df = df.rename(columns=rename_map)
       df[snr_col_name] = df[rssi_col_name] - NOISE_FLOOR_DBM
       keep_cols = ["Timestamp", rssi_col_name, snr_col_name]
       return df[keep_cols], channel

    raise ValueError(f"No I/Q or RSSI/SNR columns found in {filepath}")


# ============================================================
# MERGING LOGIC (MODIFIED)
# ============================================================
def process_ap_group(base_name, file_list, input_dir, output_folder):
    """
    Merges files, reads MAB log, and writes to current + persistent logs.
    Ensures Timestamp, Busy Time, and Idle Time are all continuous in the persistent log.
    """
    print(f"\nProcessing {base_name} ({len(file_list)} CSV files)...")
    merged_df = None
    
    for f in file_list:
        fp = os.path.join(input_dir, f)
        try:
            df_new, channel = load_node_csv(fp)
        except Exception as e:
            print(f"Skipping {f}: {e}")
            continue
        if merged_df is None:
            merged_df = df_new
        else:
            merged_df = pd.merge(merged_df, df_new, on="Timestamp", how="outer")
        print(f"Added {f} (Channel {channel})")

    if merged_df is None:
        print(f"No valid data was processed for {base_name}. No file created.")
        return

    merged_df = merged_df.sort_values("Timestamp").reset_index(drop=True)
    merged_df = merged_df.fillna(method="ffill").fillna(method="bfill")

    # Ensure all target columns exist
    for ch in TARGET_CHANNELS:
        rssi_col, snr_col = f'ch{ch}_rssi', f'ch{ch}_snr'
        if rssi_col not in merged_df.columns: merged_df[rssi_col] = 0
        if snr_col not in merged_df.columns: merged_df[snr_col] = 0

    # Read last MAB decision
    tx_channel, additional_tx_channel = get_last_mab_decision(MAB_LOG_FILE)
    merged_df.insert(1, "tx", tx_channel)
    merged_df.insert(2, "additional_tx", additional_tx_channel)
    
    print(f"INFO: Calculating Busy/Idle time based on 'additional_tx' (value={additional_tx_channel})...")
    
    # --- 1. Calculate LOCAL Busy/Idle (Resetting to 0 for this batch) ---
    for ch in TARGET_CHANNELS:
        is_busy = merged_df['additional_tx'] == ch
        busy_duration = np.where(is_busy, FIXED_MEAN_DELTA_S, 0)
        idle_duration = np.where(is_busy, 0, FIXED_MEAN_DELTA_S)
        
        merged_df[f'ch{ch}_busy_time_s'] = busy_duration.cumsum()
        merged_df[f'ch{ch}_idle_time_s'] = idle_duration.cumsum()
    
    # Define final columns
    final_cols = ["Timestamp", "tx", "additional_tx"] + \
                 [col for ch in TARGET_CHANNELS for col in 
                  (f'ch{ch}_rssi', f'ch{ch}_snr', f'ch{ch}_busy_time_s', f'ch{ch}_idle_time_s')]
    
    final_columns = [col for col in final_cols if col in merged_df.columns]
    merged_df = merged_df[final_columns]

    # --- 2. Save to CURRENT state file (OVERWRITE) ---
    current_output_path = os.path.join(output_folder, f"{base_name}.csv")
    try:
        # Round timestamp for current file
        merged_df['Timestamp'] = pd.to_numeric(merged_df['Timestamp']).round(4)
        merged_df.to_csv(current_output_path, index=False)
        print(f"SAVED (Overwrite) current state: {current_output_path}")
    except Exception as e:
        print(f"ERROR writing to {current_output_path}: {e}")

    # --- 3. Save to PERSISTENT log file (APPEND with Continuous Metrics) ---
    
    persistent_log_path = os.path.join(output_folder, f"{base_name}_all_time.csv")
    
    # A. Get offset for Timestamps
    current_ap_last_log_ts = get_last_log_timestamp(persistent_log_path)
    
    # B. Get offsets for Busy/Idle metrics (NEW)
    previous_metrics = get_last_cumulative_metrics(persistent_log_path, TARGET_CHANNELS)

    # Prepare the log dataframe
    log_df = merged_df.copy()
    
    # Re-read original numeric timestamps to avoid cumulative rounding errors
    # (merged_df has already been rounded in Step 2, so we reload or use existing if precise enough.
    #  Here we use the rounded one which is fine for appending, or re-convert).
    ts_numeric = pd.to_numeric(log_df["Timestamp"])

    # --- Apply Timestamp Offset ---
    time_offset = 0
    if current_ap_last_log_ts > 0 and not ts_numeric.empty:
        first_new_ts = ts_numeric.iloc[0] 
        time_offset = (current_ap_last_log_ts + FIXED_MEAN_DELTA_S) - first_new_ts
        print(f"INFO ({base_name}): Applying time offset of {time_offset:.4f}.")
    
    log_df['Timestamp'] = (ts_numeric + time_offset).round(4)

    # --- Apply Busy/Idle Offset (NEW) ---
    for ch in TARGET_CHANNELS:
        busy_col = f'ch{ch}_busy_time_s'
        idle_col = f'ch{ch}_idle_time_s'
        
        if busy_col in log_df.columns:
            # Add previous total to current cumulative sum
            log_df[busy_col] = (log_df[busy_col] + previous_metrics.get(busy_col, 0)).round(4)
            
        if idle_col in log_df.columns:
            # Add previous total to current cumulative sum
            log_df[idle_col] = (log_df[idle_col] + previous_metrics.get(idle_col, 0)).round(4)

    try:
        file_exists = os.path.exists(persistent_log_path)
        log_df.to_csv(
            persistent_log_path, 
            mode='a', header=not file_exists, index=False
        )
        print(f"SAVED (Append) to persistent log: {persistent_log_path}")
    except Exception as e:
        print(f"ERROR writing to persistent log {persistent_log_path}: {e}")

def run_initial_scan():
    print("--- 1. Running initial scan of all existing files... ---")
    all_files_in_dir = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(".csv")]
    files_to_process = [f for f in all_files_in_dir if re.match(r"Access_Point_", f, re.IGNORECASE)]
    
    if not files_to_process:
        print("No Access_Point CSV files found to process.")
        return

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    ap_groups = defaultdict(list)
    for f in files_to_process:
        base_match = re.match(r"(Access_Point_\d+|AP_\d+)", f, re.IGNORECASE)
        if base_match:
            ap_groups[base_match.group(1)].append(f)

    print(f"Found {len(ap_groups)} AP groups to process.")
    
    for base_name, file_list in ap_groups.items():
        process_ap_group(base_name, file_list, INPUT_DIR, OUTPUT_FOLDER)
    
    print("\n--- 2. Initial scan complete. Starting real-time watcher... ---")


# ============================================================
# REAL-TIME FILE WATCHER CLASS
# ============================================================
class MyEventHandler(FileSystemEventHandler):
    def __init__(self, input_dir, output_folder):
        self.input_dir = input_dir
        self.output_folder = output_folder
        self.last_processed = {} 
        print("Watcher initialized.")

    def process_event(self, event):
        if event.is_directory: return
        filepath = event.src_path
        filename = os.path.basename(filepath)

        if not re.match(r"Access_Point_", filename, re.IGNORECASE) or not filename.lower().endswith('.csv'):
            return

        base_match = re.match(r"(Access_Point_\d+|AP_\d+)", filename, re.IGNORECASE)
        if not base_match: return
        base_name = base_match.group(1)

        now = time.time()
        if base_name in self.last_processed and (now - self.last_processed.get(base_name)) < PROCESS_COOLDOWN:
            return
        
        self.last_processed[base_name] = now
        print(f"\n--- Change detected for {base_name} (from {filename}) ---")
        
        try:
            all_files = os.listdir(self.input_dir)
            file_list = [f for f in all_files if f.startswith(base_name) and f.lower().endswith('.csv')]
            if not file_list:
                return

            process_ap_group(
                base_name, file_list, self.input_dir, self.output_folder
            )
        
        except Exception as e:
            print(f"ERROR while processing {base_name}: {e}")

    def on_created(self, event):
        self.process_event(event)

    def on_modified(self, event):
        self.process_event(event)


# ============================================================
# ENTRY POINT
# ============================================================
def main():
    print("Main start.")
    run_initial_scan()
    
    event_handler = MyEventHandler(INPUT_DIR, OUTPUT_FOLDER)
    
    observer = Observer()
    observer.schedule(event_handler, INPUT_DIR, recursive=False)
    observer.start()
    print(f"Watching {os.path.abspath(INPUT_DIR)} for changes. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\nWatcher stopped by user.")
    observer.join()

if __name__ == "__main__":
    main()