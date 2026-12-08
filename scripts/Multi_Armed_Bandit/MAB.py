import csv
import math
import numpy as np
import time
import os
import pandas as pd
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import json

# ============================================================
# CONFIGURATION
# ============================================================
TARGET_AP_NAME = 'Access_Point_1'
NON_DFS_STATE_FILE = 'non_dfs_availability.json'

# Input file from the Merger
INPUT_FILE = os.path.abspath(f'merged_outputs_per_AP/{TARGET_AP_NAME}_all_time.csv')
WATCH_FOLDER = os.path.dirname(INPUT_FILE)

# --- CHANNEL CONFIGURATION (INDIAN REGULATORY DOMAIN) ---
# Pool A: Non-DFS Channels (The MAB selects from these)
NON_DFS_CHANNELS = [
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13,          # 2.4 GHz
    36, 40, 44, 48,                                     # 5 GHz UNII-1
    149, 153, 157, 161, 165                             # 5 GHz UNII-3
]

# Pool B: DFS Channels (Only for Periodic Monitoring)
DFS_CHANNELS = [
    52, 56, 60, 64,                                     # UNII-2A
    100, 104, 108, 112, 116, 120, 124, 128, 132, 136, 140, 144 # UNII-2C
]

# Map Bandit Arm Indices (0..N) to Channel Numbers
CHANNEL_MAP = {i: ch for i, ch in enumerate(NON_DFS_CHANNELS)}
N_ARMS = len(NON_DFS_CHANNELS)

# --- LOGIC THRESHOLDS ---
CCA_THRESHOLD = 70.0
EXPLORATION_CONSTANT = 2.0
EWMA_ALPHA = 0.2
EWMA_AIRTIME_THRESHOLD = 60.0

# DFS Logic
DFS_CHECK_INTERVAL = 50       # Monitor a DFS channel every X steps
RADAR_THRESHOLD = 0.90        # 90% Airtime Utilization = Radar Detection
DFS_STATE_FILE = 'dfs_availability.json'

# Log files
OUTPUT_FILE = 'ucb_channel_selection_log_realtime.csv'
PERSISTENT_LOG_FILE = 'ucb_all_time_log.csv'
STATE_FILE = 'mab_state.json'

FIXED_MEAN_DELTA_S = 0.005
# ============================================================

# ============================================================
# DFS STATE MANAGER
# ============================================================
class DFSState:
    def __init__(self, filepath):
        self.filepath = filepath
        self.state = self.load()
    
    def load(self):
        if not os.path.exists(self.filepath):
            # Initialize all DFS channels as "Unknown"
            return {str(ch): {"status": "Unknown", "last_checked": 0} for ch in DFS_CHANNELS}
        try:
            with open(self.filepath, 'r') as f:
                return json.load(f)
        except:
             return {str(ch): {"status": "Unknown", "last_checked": 0} for ch in DFS_CHANNELS}

    # Inside MAB.py class DFSState:

    def update(self, channel, status, timestamp, block_duration=0):
        # 1. Load current state
        current_info = self.state.get(str(channel), {})
        current_blocked_until = current_info.get("blocked_until", 0)
        
        # 2. Get current real time (Unix epoch)
        now = time.time()
        
        new_blocked_until = current_blocked_until
        final_status = status

        # 3. LOGIC: Handling Radar Detection
        if status == "Blocked":
            # Set new timer: Now + 30 minutes (1800 seconds)
            new_blocked_until = now + 1800 
            print(f"RADAR DETECTED! Blocking Ch {channel} until {time.ctime(new_blocked_until)}")
            
        # 4. LOGIC: Handling "Clear" Signal
        elif status == "Available":
            # If currently inside the penalty box, FORCE it to stay Blocked
            if now < current_blocked_until:
                final_status = "Blocked"
                remaining = int(current_blocked_until - now)
                print(f"Ch {channel} is clear, but Non-Occupancy Period active. Wait {remaining}s.")
            else:
                # Timer expired (or never existed), safe to use
                new_blocked_until = 0
                final_status = "Available"

        # 5. Save State
        self.state[str(channel)] = {
            "status": final_status,
            "last_checked": timestamp,
            "blocked_until": new_blocked_until
        }
        self.save()

    def save(self):
        with open(self.filepath, 'w') as f:
            json.dump(self.state, f, indent=4)

# ============================================================
# NON-DFS STATE MANAGER (STORES RAW BUSY RATIOS)
# ============================================================
class NonDFSState:
    def __init__(self, filepath):
        self.filepath = filepath
        self.state = self.load()
    
    def load(self):
        if not os.path.exists(self.filepath):
            return {} 
        try:
            with open(self.filepath, 'r') as f:
                return json.load(f)
        except:
             return {}

    def update(self, channel, busy_ratio, timestamp):
        # Store as raw number (float)
        self.state[str(channel)] = {
            "busy_ratio": round(busy_ratio, 6), # Store raw ratio (e.g., 0.4512)
            "last_updated": timestamp
        }
        self.save()

    def save(self):
        with open(self.filepath, 'w') as f:
            json.dump(self.state, f, indent=4)

# ============================================================
# UCB1 CLASS
# ============================================================
class UCB1:
    def __init__(self, n_arms, exploration_param=EXPLORATION_CONSTANT):
        self.n_arms = n_arms
        self.exploration_param = exploration_param
        self.counts = np.zeros(n_arms, dtype=int)
        self.values = np.zeros(n_arms, dtype=float)

    def select_arm(self, total_steps):
        # Exploration Phase: Try each arm once
        untried_arms = np.where(self.counts == 0)[0]
        if untried_arms.size > 0:
            return untried_arms[np.random.randint(0, untried_arms.size)]
        
        # Exploitation Phase: UCB Calculation
        # Avoid division by zero with small epsilon or by ensuring counts > 0
        exploration_term = np.sqrt(
            (self.exploration_param * math.log(total_steps)) / (self.counts + 1e-9)
        )
        ucb_scores = self.values + exploration_term
        return np.argmax(ucb_scores)

    def update(self, arm_index, reward):
        self.counts[arm_index] += 1
        n = self.counts[arm_index]
        old_value = self.values[arm_index]
        self.values[arm_index] = old_value + (reward - old_value) / n

# ============================================================
# STATE MANAGEMENT (LOAD/SAVE)
# ============================================================
def load_bandit_state(state_file, n_arms):
    """
    Loads MAB state AND cumulative stats for all channels.
    """
    # Defaults
    empty_channel_stats = {str(ch): {'busy': 0.0, 'idle': 0.0} for ch in (NON_DFS_CHANNELS + DFS_CHANNELS)}
    
    if not os.path.exists(state_file):
        print("INFO: No state file found. Starting fresh.")
        return UCB1(n_arms), 0, empty_channel_stats, set(), np.zeros(n_arms), 0
    
    try:
        with open(state_file, 'r') as f:
            data = json.load(f)
        
        # Validation: If arm count changed, reset
        if len(data['counts']) != n_arms:
            print("WARN: Channel configuration changed. Resetting state.")
            return UCB1(n_arms), 0, empty_channel_stats, set(), np.zeros(n_arms), 0

        bandit = UCB1(n_arms=n_arms)
        bandit.counts = np.array(data['counts'], dtype=int)
        bandit.values = np.array(data['values'], dtype=float)
        
        total_steps = int(data['total_steps'])
        
        # Load cumulative stats for ALL channels (Critical for Instant delta calc)
        # Merge saved stats with defaults to handle any new channels added to config
        saved_stats = data.get('channel_stats', {})
        channel_stats = empty_channel_stats.copy()
        channel_stats.update(saved_stats)
        
        ewma_airtime_values = np.array(data.get('ewma_airtime_values', np.zeros(n_arms)), dtype=float)
        processed_timestamps = set(str(ts) for ts in data['processed_timestamps'])
        dfs_rr_index = int(data.get('dfs_rr_index', 0))

        print(f"Successfully loaded bandit state. Total steps: {total_steps}")
        return bandit, total_steps, channel_stats, processed_timestamps, ewma_airtime_values, dfs_rr_index

    except Exception as e:
        print(f"ERROR loading state file: {e}. Resetting.")
        return UCB1(n_arms), 0, empty_channel_stats, set(), np.zeros(n_arms), 0

def save_bandit_state(state_file):
    global bandit, total_steps, channel_stats, processed_timestamps, ewma_airtime_values, dfs_rr_index
    try:
        serializable_timestamps = [pd.to_numeric(ts) for ts in processed_timestamps]
        state = {
            "total_steps": total_steps,
            "counts": bandit.counts.tolist(),
            "values": bandit.values.tolist(),
            "channel_stats": channel_stats, # Saves cumulative Busy/Idle for ALL channels
            "processed_timestamps": serializable_timestamps,
            "ewma_airtime_values": ewma_airtime_values.tolist(),
            "dfs_rr_index": dfs_rr_index
        }
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=4)
    except Exception as e:
        print(f"ERROR saving bandit state: {e}")

# ============================================================
# HELPER: Get Last Timestamp
# ============================================================
def get_last_log_timestamp(log_file, ts_column='Timestamp'):
    try:
        if not os.path.exists(log_file): return 0
        df_log = pd.read_csv(log_file)
        if df_log.empty: return 0
        last_ts = pd.to_numeric(df_log[ts_column]).iloc[-1]
        return last_ts
    except Exception:
        return 0

# ============================================================
# GLOBAL VARIABLES
# ============================================================
bandit = None
dfs_manager = None
non_dfs_manager = None
total_steps = 0
channel_stats = {} # Stores { "1": {busy: X, idle: Y}, "52": ... }
processed_timestamps = set()
ewma_airtime_values = None
dfs_rr_index = 0 # Round-robin index for DFS monitoring

output_file_handle, output_writer, header_written = None, None, False
persistent_log_handle, persistent_log_writer, persistent_header_written = None, None, False

mab_time_offset = 0
mab_offset_initialized = False
last_log_ts_from_mab = 0

# ============================================================
# CORE LOGIC
# ============================================================
def process_file_update():
    global total_steps, channel_stats, processed_timestamps, dfs_rr_index
    global output_writer, header_written
    global persistent_log_writer, persistent_header_written 
    global mab_time_offset, mab_offset_initialized, last_log_ts_from_mab
    #global bandit, ewma_airtime_values, dfs_manager
    global bandit, ewma_airtime_values, dfs_manager, non_dfs_manager

    time.sleep(0.2) 

    try:
        df = pd.read_csv(INPUT_FILE)
        if df.empty: return
        if 'Timestamp' not in df.columns: return
        
        df['Timestamp'] = df['Timestamp'].astype(str)
        df = df.sort_values(by='Timestamp')

        # --- TIMING OFFSET LOGIC ---
        if not mab_offset_initialized:
            if last_log_ts_from_mab > 0:
                ts_series_numeric = pd.to_numeric(df['Timestamp'])
                first_new_ts = None
                for idx, ts_str in enumerate(df['Timestamp']):
                    if ts_str not in processed_timestamps:
                        first_new_ts = ts_series_numeric.iloc[idx]
                        break
                if first_new_ts is not None:
                    mab_time_offset = (last_log_ts_from_mab + FIXED_MEAN_DELTA_S) - first_new_ts
                    print(f"INFO (MAB): Applying time offset of {mab_time_offset:.4f}.")
                    mab_offset_initialized = True
            else:
                mab_offset_initialized = True

        # --- HEADER LOGIC ---
        new_header = None
        if (not header_written and output_writer) or (not persistent_header_written and persistent_log_writer):
            new_header = list(df.columns) + ['ucb_selected_channel', 'ucb_observed_reward_delta', 'dfs_check_status']

        if not header_written and output_writer:
            output_writer.writerow(new_header)
            header_written = True
        
        if not persistent_header_written and persistent_log_writer:
            persistent_log_writer.writerow(new_header)
            persistent_header_written = True

        new_rows_processed = 0

        # --- ROW PROCESSING LOOP ---
        for _, row in df.iterrows():
            timestamp_str = row['Timestamp']
            if timestamp_str in processed_timestamps: continue
            
            new_rows_processed += 1
            total_steps += 1
            
            # 1. Identify what happened in this step
            # 'additional_tx' contains the channel chosen in the PREVIOUS step
            executed_channel = int(float(row.get('additional_tx', 1))) 
            
            # 2. Get Cumulative Stats for this channel from the ROW
            curr_busy = float(row.get(f'ch{executed_channel}_busy_time_s', 0.0))
            curr_idle = float(row.get(f'ch{executed_channel}_idle_time_s', 0.0))
            
            # 3. Get Cumulative Stats for this channel from HISTORY (State)
            prev_stats = channel_stats.get(str(executed_channel), {'busy': 0.0, 'idle': 0.0})
            prev_busy = prev_stats['busy']
            prev_idle = prev_stats['idle']
            
            # 4. Calculate DELTAS (Instantaneous)
            delta_busy = curr_busy - prev_busy
            delta_idle = curr_idle - prev_idle
            total_delta = delta_busy + delta_idle
            
            # Avoid div/0
            if total_delta <= 0: total_delta = 1.0 
            
            instant_busy_ratio = delta_busy / total_delta
            
            # Update History with current cumulative values
            channel_stats[str(executed_channel)] = {'busy': curr_busy, 'idle': curr_idle}

            log_dfs_status = "N/A"
            delta_reward = 0.0

            # === BRANCH 1: WAS THIS A DFS MONITORING STEP? ===
            if executed_channel in DFS_CHANNELS:
                print(f"[{timestamp_str}] DFS CHECK on Ch {executed_channel}. Instant Busy: {instant_busy_ratio*100:.1f}%")
                
                if instant_busy_ratio >= RADAR_THRESHOLD:
                    dfs_manager.update(executed_channel, "Blocked", timestamp_str)
                    log_dfs_status = "BLOCKED"
                else:
                    dfs_manager.update(executed_channel, "Available", timestamp_str)
                    actual_status = dfs_manager.state[str(executed_channel)]["status"]
                    log_dfs_status = "CLEAR" if actual_status == "Available" else "NOP_WAIT"
                
                # Do NOT update Bandit for DFS channels
                # We select the NEXT channel below (which will likely be a Non-DFS one)
            
            # === BRANCH 2: WAS THIS A BANDIT STEP? ===
            elif executed_channel in NON_DFS_CHANNELS:
                # Find Arm Index
                non_dfs_manager.update(executed_channel, instant_busy_ratio, timestamp_str)
                try:
                    # Invert the map: Channel -> Index
                    arm_index = NON_DFS_CHANNELS.index(executed_channel)
                    
                    # Reward = Delta Idle Time (We want to maximize Idle time)
                    # NOTE: MAB updates based on the *previous* decision's outcome.
                    delta_reward = delta_idle
                    
                    # EWMA Logic for Airtime (using the calculated instant ratio)
                    ewma_airtime_values[arm_index] = (EWMA_ALPHA * (instant_busy_ratio * 100.0)) + \
                                                     ((1 - EWMA_ALPHA) * ewma_airtime_values[arm_index])

                    # Penalty Logic
                    if instant_busy_ratio * 100.0 >= CCA_THRESHOLD:
                         delta_reward = 0
                    elif ewma_airtime_values[arm_index] >= EWMA_AIRTIME_THRESHOLD:
                         delta_reward = 0
                    
                    # Update Bandit
                    bandit.update(arm_index, delta_reward)
                    print(f"[{timestamp_str}] BANDIT UPDATE Ch {executed_channel}. Reward: {delta_reward:.4f}")
                
                except ValueError:
                    print(f"WARN: Executed channel {executed_channel} not in config.")

            # === SELECTION LOGIC FOR NEXT STEP ===
            # Decide what to do NEXT (t+1)
            
            next_channel_selection = 0
            
            # Check if we should Pause & Monitor DFS
            # We use (total_steps + 1) because this decision is for the FUTURE step
            if (total_steps + 1) % DFS_CHECK_INTERVAL == 0:
                # --- DFS MONITORING SELECTION ---
                dfs_rr_index = (dfs_rr_index + 1) % len(DFS_CHANNELS)
                next_channel_selection = DFS_CHANNELS[dfs_rr_index]
                print(f"--> NEXT STEP: PAUSE MAB. MONITORING DFS CH {next_channel_selection}")
                
            else:
                # --- STANDARD BANDIT SELECTION ---
                chosen_arm_index = bandit.select_arm(total_steps)
                next_channel_selection = NON_DFS_CHANNELS[chosen_arm_index]

            # === LOGGING ===
            current_original_ts_numeric = pd.to_numeric(timestamp_str)
            base_row_data = list(row) + [next_channel_selection, delta_reward, log_dfs_status]
            
            if output_writer:
                realtime_row = base_row_data[:]
                realtime_row[0] = round(current_original_ts_numeric, 4) 
                output_writer.writerow(realtime_row)
            
            if persistent_log_writer:
                persistent_row = base_row_data[:]
                offset_timestamp = current_original_ts_numeric + mab_time_offset
                persistent_row[0] = round(offset_timestamp, 4) 
                persistent_log_writer.writerow(persistent_row)

            processed_timestamps.add(timestamp_str)

        if new_rows_processed > 0:
            if output_file_handle: output_file_handle.flush()
            if persistent_log_handle: persistent_log_handle.flush()
            save_bandit_state(STATE_FILE)

    except Exception as e:
        print(f"Error in process_file_update: {e}")
        import traceback
        traceback.print_exc()

# ============================================================
# FILE WATCHER CLASS
# ============================================================
class MyFileWatcher(FileSystemEventHandler):
    def __init__(self, filename_to_watch):
        self.filename_to_watch = os.path.abspath(filename_to_watch)

    def on_modified(self, event):
        if event.is_directory: return
        if os.path.abspath(event.src_path) == self.filename_to_watch:
            process_file_update()

    def on_created(self, event):
        if event.is_directory: return
        if os.path.abspath(event.src_path) == self.filename_to_watch:
            process_file_update()

# ============================================================
# ENTRY POINT
# ============================================================
def main():
    global output_file_handle, output_writer
    global persistent_log_handle, persistent_log_writer, persistent_header_written
    global bandit, total_steps, channel_stats, processed_timestamps
    global last_log_ts_from_mab, ewma_airtime_values, dfs_rr_index, dfs_manager
    global dfs_manager, non_dfs_manager

    if not os.path.exists(WATCH_FOLDER):
        print(f"Error: Watch folder '{WATCH_FOLDER}' does not exist.")
        return

    # 1. Load DFS and non-DFS State
    dfs_manager = DFSState(DFS_STATE_FILE)
    non_dfs_manager = NonDFSState(NON_DFS_STATE_FILE)
    
    # 2. Load Bandit State
    (bandit, total_steps, channel_stats, processed_timestamps, 
     ewma_airtime_values, dfs_rr_index) = load_bandit_state(STATE_FILE, N_ARMS)
    
    # 3. Check Persistence
    last_log_ts_from_mab = get_last_log_timestamp(PERSISTENT_LOG_FILE)
    if os.path.exists(PERSISTENT_LOG_FILE):
        persistent_header_written = True
        print(f"Persistent log found. Last TS: {last_log_ts_from_mab}.")
    else:
        persistent_header_written = False
        print(f"Persistent log not found. Creating new file.")

    try:
        output_file_handle = open(OUTPUT_FILE, 'w', newline='', encoding='utf-8')
        output_writer = csv.writer(output_file_handle)
        
        persistent_log_handle = open(PERSISTENT_LOG_FILE, 'a', newline='', encoding='utf-8')
        persistent_log_writer = csv.writer(persistent_log_handle)
        
        print(f"--- Starting Real-Time UCB Watcher (DFS ENABLED) ---")
        process_file_update()
        print("Watching...")

        event_handler = MyFileWatcher(INPUT_FILE)
        observer = Observer()
        observer.schedule(event_handler, WATCH_FOLDER, recursive=False)
        observer.start()

        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n--- Simulation Stopped by User ---")
    except Exception as e:
        print(f"Critical error: {e}")
    finally:
        if output_file_handle: output_file_handle.close()
        if persistent_log_handle: persistent_log_handle.close()
        save_bandit_state(STATE_FILE)

if __name__ == "__main__":
    main()