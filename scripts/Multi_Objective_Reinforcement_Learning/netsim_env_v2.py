import gymnasium as gym
import numpy as np
import pandas as pd
import os
import csv
import time
import math

from v3 import NetSimConfig, run_netsim_cli
from io_utils import load_table 

class NetSimGlobalEnv(gym.Env):
    def __init__(self, config_path, app_path, iopath, license_path):
        super().__init__()
        
        self.config_path = config_path
        self.app_path = app_path
        self.iopath = iopath
        self.license_path = license_path
        self.output_dir = os.path.join(os.curdir, "output_logs")
        os.makedirs(self.output_dir, exist_ok=True)
        
        self.log_file = os.path.join(self.output_dir, "training_log_detailed.csv")
        self._init_logging()

        self.netsim_tool = NetSimConfig(self.config_path)
        self.aps = self.netsim_tool.get_all_access_points()
        self.num_aps = len(self.aps)
        print(f"[Env] Initialized for {self.num_aps} APs")

        # --- TUNABLE PARAMETERS (Matches Offline Generation) ---
        self.num_features = 12  # <--- UPDATED to 12
        self.num_objectives = 3 # Tput, Lat, Retry
        
        self.VALID_CHANNELS = ["1_2412", "2_2417", "3_2422", "4_2427", "5_2432",
                               "6_2437", "7_2442", "8_2447", "9_2452", "10_2457", "11_2462"]
        
        self.MAX_THROUGHPUT_MBPS = 20.0   
        self.MAX_POWER_DBM = 100.0
        self.RSSI_MIN = -95.0
        self.RSSI_MAX = -30.0
        self.MAX_LATENCY_US = 20000.0 
        self.INTERFERENCE_THRESHOLD = -85.0

        self.BAND_LIMITS = {
            "2.4": {"min": 2412, "max": 2472},
            "5":   {"min": 5180, "max": 5825}
        }

        self.min_power = 5.0
        self.max_power = 30.0
        self.power_change = 5
        self.num_actions = 4

        # Initialize State Dictionary
        self.ap_states = {}
        for ap in self.aps:
            phy = ap.get_wireless_phy_params()
            pwr = float(phy.get('TX_POWER', 20))
            raw_ch = str(phy.get('STANDARD_CHANNEL', '1_2412'))
            band = str(phy.get('FREQUENCY_BAND', '2.4'))
            width = str(phy.get('BANDWIDTH', '20'))
            # Channel Index Logic
            if raw_ch in self.VALID_CHANNELS:
                idx = self.VALID_CHANNELS.index(raw_ch)
            else:
                try: idx = int(raw_ch.split('_')[0]) - 1
                except: idx = 0
            idx = max(0, min(idx, len(self.VALID_CHANNELS)-1))
            
            safe_ch_str = self.VALID_CHANNELS[idx]
            
            self.ap_states[ap.name] = {
                'pwr': pwr,
                'ch_str': safe_ch_str,
                'ch_num': int(safe_ch_str.split('_')[0]),
                'band': band,
                'width': width,
                'steps_since_change': 0,
            }
            # Enforce initial state in config
            ap.set_wireless_phy_param('TX_POWER', pwr)
            ap.set_wireless_phy_param('STANDARD_CHANNEL', safe_ch_str)
            ap.set_wireless_phy_param('FREQUENCY_BAND', band)
            ap.set_wireless_phy_param('BANDWIDTH', width)
        self.netsim_tool.save_config(self.config_path)
        self.step_count = 0

    def _init_logging(self):
        with open(self.log_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Step', 'Timestamp', 'Avg_Tput', 'Avg_Lat', 'Avg_Retry', 'Reward_Scalar', 'AP_Status'])

    def reset(self, seed=None):
        self.step_count = 0
        print("[Env] Resetting environment (Running Baseline)...")
        self._run_simulation()
        
        # Calculate initial observation
        obs, _, _ = self._compute_state_and_rewards()
        return np.nan_to_num(obs, nan=0.0), {}

    def step(self, action):
        self.step_count += 1
        print(f"[NetSim] Step {self.step_count}...")
        
        # 1. Apply Actions
        action_matrix = np.reshape(action, (self.num_aps, self.num_actions)) # 4 actions TX_pwr,band, bandwitdh, channel
        config_changed = False
        for i, ap in enumerate(self.aps):
            p_act_norm = action_matrix[i, 0]
            band_act_norm = action_matrix[i, 1]
            width_act_norm = action_matrix[i, 2]
            c_act_norm = action_matrix[i, 3]
            
            state = self.ap_states[ap.name]
            prev_p, prev_c,prev_b,prev_w = state['pwr'], state['ch_str'],state['band'],state['width']
            prev_band_idx = 1.0 if str(prev_b) == '5' else 0.0
            raw_width = float(prev_w)
            width_idx = float(np.log2(max(raw_width, 20.0) / 20.0) / 3.0)
            # Power Update
            action_p = min(math.floor((p_act_norm+1.0)*self.power_change/2), self.power_change-1) - math.floor(self.power_change/2)
            state['pwr'] = np.clip(prev_p + action_p, self.min_power, self.max_power)

            # Channel Update
            norm_idx = (c_act_norm + 1.0) / 2.0
            idx = int(norm_idx * (len(self.VALID_CHANNELS) - 1))
            idx = max(0, min(idx, len(self.VALID_CHANNELS) - 1))
            state['ch_str'] = self.VALID_CHANNELS[idx]
            state['ch_num'] = int(state['ch_str'].split('_')[0])

            # Band Update
            band_idx = 1.0 if band_act_norm >= 0.5 else 0.0
            state['band'] = '5' if band_idx == 1.0 else '2.4'

            # Width Update
            width_idx = np.clip(width_act_norm, 0.0, 1.0)
            raw_width = 20.0 * (2 ** (width_idx * 3.0))
            if raw_width < 40.0:
                state['width'] = '20'
            elif raw_width < 80.0:
                state['width'] = '40'
            elif raw_width < 160.0:
                state['width'] = '80'
            else:
                state['width'] = '160'                

            if state['pwr'] != prev_p or state['ch_str'] != prev_c or state['band'] != prev_b or state['width'] != prev_w:
                config_changed = True
                ap.set_wireless_phy_param('TX_POWER', state['pwr'])
                ap.set_wireless_phy_param('STANDARD_CHANNEL', state['ch_str'])
                ap.set_wireless_phy_param('FREQUENCY_BAND', state['band'])
                ap.set_wireless_phy_param('BANDWIDTH', state['width'])

        if config_changed:
            self.netsim_tool.save_config(self.config_path)

        # 2. Run Simulation
        sim_success = self._run_simulation()

        # 3. Calculate Observation & Rewards (New Logic)
        obs, objectives_flat, metrics_dict = self._compute_state_and_rewards()

        scalar_reward = np.sum(objectives_flat[0::3]) # Sum of all Tput scores
        
        info = {
            'rewards_vec': objectives_flat, # The 3-objective vector for PPO
            'raw_metrics': metrics_dict
        }

        # Logging
        self._log_step_data(metrics_dict, scalar_reward)

        if not sim_success:
            print("CRASHED!")
            # Penalize
            scalar_reward -= 100.0
            # Set objectives to bad values
            bad_vec = []
            for _ in range(self.num_aps):
                bad_vec.extend([0.0, 1.0, 1.0]) # Zero Tput, Max Lat, Max Retry
            info['rewards_vec'] = np.array(bad_vec, dtype=np.float32)

        return np.nan_to_num(obs, nan=0.0), scalar_reward, False, info
    
    def get_throughput_metrics(self, ap_names, df):
        pid_col = 'Packet Id' if 'Packet Id' in df.columns else 'PacketId'
        if pid_col not in df.columns: 
            return {}
        
        data_df = df[df[pid_col] != 0].copy()
        if data_df.empty: 
            return {}

        metrics = {}
        
        for ap in ap_names:
            key = ap.upper()
            dl_rows = data_df[data_df['Transmitter'] == key]
            tp_col = 'Throughput(Mbps)' if 'Throughput(Mbps)' in data_df.columns else ('Throughput (Mbps)' if 'Throughput (Mbps)' in data_df.columns else None)
            if tp_col is None:
                dl_tp = 0.0
                ul_tp = 0.0
            else:
                dl_tp = dl_rows[tp_col].mean() if not dl_rows.empty else 0.0
                ul_rows = data_df[data_df['Receiver'] == key]
                ul_tp = ul_rows[tp_col].mean() if not ul_rows.empty else 0.0
            metrics[key] = {"dl_tp": float(dl_tp), "ul_tp": float(ul_tp)}
        return metrics

    def get_retry_metrics(self, ap_names, df):
        pid_col = 'Packet Id' if 'Packet Id' in df.columns else 'PacketId'
        if pid_col not in df.columns:
            return {}

        data_df = df[df[pid_col] != 0].copy()
        if data_df.empty:
            return {}

        metrics = {}
        
        for ap in ap_names:
            key = ap.upper()
            ap_rows = data_df[data_df['Device Name'] == key]
            if not ap_rows.empty and 'RetryCount' in ap_rows.columns:
                retry_count = len(ap_rows[ap_rows['RetryCount'] > 0])
                metrics[key] = float((retry_count / len(ap_rows)) * 100.0)
            elif not ap_rows.empty and 'Retry_Rate' in ap_rows.columns:
                # If a rate column is present, take mean
                metrics[key] = float(ap_rows['Retry_Rate'].mean())
            else:
                metrics[key] = 0.0
        return metrics

    def get_latency_metrics(self, backoff_df, link_df):
        if backoff_df.empty:
            return {}

        pid_col = 'Packet Id' if 'Packet Id' in backoff_df.columns else 'PacketId'
        if pid_col not in backoff_df.columns:
            return {}

        packet_latency = backoff_df.groupby(["Device Name", pid_col])["BackOffTime"].sum().reset_index()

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

        merged = pd.merge(packet_latency, mapping, on="Device Name", how="inner")
        if merged.empty: 
            return {}

        metrics = {}
        per_ap_p95 = merged.groupby("AP")["BackOffTime"].quantile(0.95).reset_index()
        for _, row in per_ap_p95.iterrows():
            metrics[str(row["AP"]).upper()] = float(row["BackOffTime"])
        return metrics

    def get_rssi_metrics(self, df):
        if df.empty:
            return {}

        metrics = {}
        if 'Transmitter Name' not in df.columns:
            return {}

        all_transmitters = df['Transmitter Name'].unique()
        ap_names = [n for n in all_transmitters if isinstance(n, str) and 'ACCESS_POINT' in n.upper()]
        
        for ap in ap_names:
            key = ap.upper()
            ap_rows = df[df['Transmitter Name'] == ap]
            if not ap_rows.empty and 'Rx_Power(dBm)' in ap_rows.columns:
                metrics[key] = float(ap_rows['Rx_Power(dBm)'].mean())
            else:
                metrics[key] = float(self.RSSI_MIN)
        return metrics

    def get_adjacency_from_logs(self, radio_df, link_df, ap_configs, sorted_aps):
        num_aps = len(sorted_aps)
        adj = np.eye(num_aps, dtype=np.float32)
        interactions = set()
        if not radio_df.empty and 'Transmitter Name' in radio_df.columns and 'Receiver Name' in radio_df.columns:
            mask = (radio_df['Transmitter Name'].isin(sorted_aps)) & \
                (radio_df['Receiver Name'].isin(sorted_aps)) & \
                (radio_df['Rx_Power(dBm)'] > self.INTERFERENCE_THRESHOLD)
            
            radio_pairs = radio_df.loc[mask, ['Transmitter Name', 'Receiver Name']].values
            for tx, rx in radio_pairs:
                interactions.add((tx, rx))
                interactions.add((rx, tx)) # Interference is mutual

        if not link_df.empty and 'Transmitter' in link_df.columns and 'Receiver' in link_df.columns:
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

                ch_str_a = str(ap_configs.get(name_a, {}).get('channel', '1'))
                ch_a = int(ch_str_a.split('_')[0]) if '_' in ch_str_a else int(ch_str_a)
                
                ch_str_b = str(ap_configs.get(name_b, {}).get('channel', '1'))
                ch_b = int(ch_str_b.split('_')[0]) if '_' in ch_str_b else int(ch_str_b)
                
                is_overlapping = 1.0 if abs(ch_a - ch_b) < 3 else 0.0
                if is_visible and is_overlapping:
                    adj[i, j] = 1.0
                    
        return adj.flatten()

    def _compute_state_and_rewards(self):

        log_dir = os.path.join(self.iopath, "log")
        try:
            # Using standard pandas read_csv as NetSim outputs CSVs locally
            link_df = pd.read_csv(os.path.join(log_dir, "Link_Packet_Log.csv"))
            backoff_df = pd.read_csv(os.path.join(log_dir, "IEEE802_11_Backofflog.csv"))
            radio_df = pd.read_csv(os.path.join(log_dir, "IEEE_802_11_Radio_Measurements_Log.csv"))
            app_log_path = os.path.join(log_dir, "Application_Packet_Log.csv")

            # if os.path.exists(app_log_path):
                # app_df = pd.read_csv(app_log_path)
            # else:
                # app_df = pd.DataFrame()
        except Exception as e:
            print(f"[Env] Read Error: {e}")
            # link_df, backoff_df, radio_df, app_df = [pd.DataFrame()] * 4

        # Use helper metrics functions (instance methods)
        ap_names = [ap.name for ap in self.aps]

        tp_metrics = self.get_throughput_metrics(ap_names, link_df)  # keys uppercase
        retry_metrics = self.get_retry_metrics(ap_names, backoff_df)
        lat_metrics = self.get_latency_metrics(backoff_df, link_df)
        rssi_metrics = self.get_rssi_metrics(radio_df)
        # Build ap_configs for adjacency and to fetch channel/bandwidth info
        ap_configs = {ap.name: ap.get_wireless_phy_params() for ap in self.aps}
        # --- PASS 1: TOTALS ---
        ap_metrics = {}
        total_nw_tp = 0.0
        total_nw_retry = 0.0
        total_nw_lat = 0.0

        for ap in self.aps:
            name = ap.name
            key = name.upper()

            tp = tp_metrics.get(key, {"dl_tp": 0.0, "ul_tp": 0.0})
            dl_tp = float(tp.get("dl_tp", 0.0))
            ul_tp = float(tp.get("ul_tp", 0.0))

            retry = float(retry_metrics.get(key, 0.0))
            lat = float(lat_metrics.get(key, 0.0))
            rssi = float(rssi_metrics.get(key, self.RSSI_MIN))

            ap_metrics[name] = {'dl_tp': dl_tp, 'ul_tp': ul_tp, 'retry': retry, 'lat': lat, 'rssi': rssi}
            
            total_nw_tp += (dl_tp + ul_tp)
            total_nw_retry += retry
            total_nw_lat += lat

        active_count = max(1, self.num_aps)
        total_nw_tp = max(total_nw_tp, 1e-6)
        avg_nw_retry = max(total_nw_retry / active_count, 1e-6)
        avg_nw_lat = max(total_nw_lat / active_count, 1e-6)

        # --- PASS 2: FEATURES & OBJECTIVES ---
        obs_list = []
        objectives_list = [] # [Tput, Lat, Retry] flattened later

        for ap in self.aps:
            name = ap.name
            st = self.ap_states[name]
            stats = ap_metrics[name]
            # 1. Config Features
            tx_power = st['pwr'] / self.MAX_POWER_DBM
            
            band_str = str(st['band'])
            band_idx = 1.0 if '5' in band_str else 0.0
            
            raw_width = float(st['width'])
            width_idx = np.clip(np.log2(max(raw_width, 20.0) / 20.0) / 3.0, 0.0, 1.0)

            # Freq Norm
            ch_num = st['ch_num']

            if ch_num <= 14: freq = 2412 + (ch_num-1)*5
            else: freq = 5180 + (ch_num-36)*5
            
            limits = self.BAND_LIMITS['5'] if band_idx == 1.0 else self.BAND_LIMITS['2.4']
            freq_norm = max(0.0, min(1.0, (freq - limits['min']) / (limits['max'] - limits['min'])))

            # 2. Dynamic Features
            dl_norm = stats['dl_tp'] / self.MAX_THROUGHPUT_MBPS
            ul_norm = stats['ul_tp'] / self.MAX_THROUGHPUT_MBPS
            rssi_norm = (stats['rssi'] - self.RSSI_MIN) / (self.RSSI_MAX - self.RSSI_MIN)
            retry_norm = stats['retry'] / 100.0
            lat_norm = stats['lat'] / self.MAX_LATENCY_US

            # 3. Relative Features
            rel_tp = min(1.0, (stats['dl_tp'] + stats['ul_tp']) / total_nw_tp)
            rel_retry = min(1.0, stats['retry'] / avg_nw_retry)
            rel_lat = min(1.0, stats['lat'] / avg_nw_lat)

            # Append 12 Features
            obs_list.extend([
                tx_power, band_idx, width_idx, freq_norm,
                dl_norm, ul_norm, rssi_norm, retry_norm, lat_norm,
                rel_tp, rel_retry, rel_lat
            ])

            # Objectives
            obj_tput = np.log1p(dl_norm * 10.0)
            obj_lat = lat_norm
            obj_retry = retry_norm
            objectives_list.extend([obj_tput, obj_lat, obj_retry])

        # --- ADJACENCY (Log-Driven) ---
        adj_flat = self.get_adjacency_from_logs(radio_df, link_df, ap_configs, ap_names)

        full_obs = np.concatenate([np.array(obs_list), adj_flat]).astype(np.float32)
        objectives_flat = np.array(objectives_list, dtype=np.float32)

        return full_obs, objectives_flat, ap_metrics

    def _run_simulation(self):
        # Cleanup
        log_dir = os.path.join(self.iopath, "log")
        if os.path.exists(log_dir):
            for f in os.listdir(log_dir):
                try: os.remove(os.path.join(log_dir, f))
                except: pass
        
        # CLI
        ret_code, _, _ = run_netsim_cli(
            netsimcore_exe=os.path.join(self.app_path, "NetSimCore.exe"),
            apppath=self.app_path,
            iopath=self.iopath,
            license_path=self.license_path,
            show_cmd=False
        )
        return (ret_code == 0)

    def _log_step_data(self, metrics, reward):
        try:
            # Average stats for quick logging
            avg_tp = np.mean([m['dl_tp'] for m in metrics.values()])
            avg_lat = np.mean([m['lat'] for m in metrics.values()])
            avg_retry = np.mean([m['retry'] for m in metrics.values()])
            
            ap_status = " | ".join([f"{name}:P{self.ap_states[name]['pwr']:.0f}" for name in self.ap_states])

            with open(self.log_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    self.step_count,
                    time.strftime("%H:%M:%S"),
                    f"{avg_tp:.2f}",
                    f"{avg_lat:.2f}",
                    f"{avg_retry:.2f}",
                    f"{reward:.4f}",
                    ap_status
                ])
        except Exception as e:
            print(f"Logging Error: {e}")