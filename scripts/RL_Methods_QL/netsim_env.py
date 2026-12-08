import gymnasium as gym
import numpy as np
import pandas as pd
import os
import time
from v3 import NetSimConfig, run_netsim_cli

# --- 1. SYSTEM CONFIGURATION ---
MAX_THROUGHPUT_MBPS = 20.0   
MAX_POWER_DBM = 100.0
RSSI_MIN = -95.0
RSSI_MAX = -30.0
MAX_LATENCY_US = 20000.0  # Normalized against 20ms

# Weights
W_TPUT  = 1.0
W_LAT   = 0.5
W_RETRY = 0.5

BAND_LIMITS = {
    "2.4": {"min": 2412, "max": 2472},
    "5":   {"min": 5180, "max": 5825}
}

class NetSimGlobalEnv(gym.Env):
    def __init__(self, config_path, app_path, iopath, license_path):
        super(NetSimGlobalEnv, self).__init__()
        
        self.config_path = config_path
        self.app_path = app_path
        self.iopath = iopath
        self.license_path = license_path

        # --- LOAD TOPOLOGY ---
        self.netsim_tool = NetSimConfig(self.config_path)
        self.aps = self.netsim_tool.get_all_access_points()
        self.num_aps = len(self.aps)
        print(f"[Env] Initialized Global Planner for {self.num_aps} APs")

        # --- VALID CHANNELS / WIDTHS ---
        self.VALID_CHANNELS = {
            "2.4_20":[
                "1_2412", "2_2417", "3_2422", "4_2427", "5_2432", 
                "6_2437", "7_2442", "8_2447", "9_2452", "10_2457", "11_2462", "12_2467", "13_2472"
            ],
            "2.4_40":["3_2422","11_2462"],
            "5_20":["36_5180","40_5200","44_5220","48_5240","52_5260","56_5280","60_5300","64_5320",
                "100_5500","104_5520","108_5540","112_5560","116_5580","120_5600","124_5620","128_5640",
                "132_5660","136_5680","140_5700","144_5720","149_5745","153_5765","157_5785","161_5805","165_5825"],
            "5_40":["38_5190","46_5230","54_5270","62_5310","102_5510","110_5510","118_5590","126_5630","134_5670","142_5710","151_5755","159_5795"],
            "5_80":["42_5210", "58_5290", "106_5530", "122_5610", "138_5690", "155_5775"],
            "5_160":["50_5250","114_5570"]
        }

        self.VALID_CHANNEL_WIDTHS = {"2.4":["20","40"], "5":["20","40","80","160"]}
        
        # --- SPACES ---
        # Action: 4 per AP (Power, Band, Width, Channel)
        self.action_space = gym.spaces.Box(
            low=-1.0, high=1.0, shape=(self.num_aps * 4,), dtype=np.float32
        )
        
        # Observation: 12 per AP (Matched to state_space.py)
        # 1.TxPower, 2.Band, 3.Width, 4.Freq, 5.DL_TP, 6.UL_TP, 
        # 7.RSSI, 8.Retry, 9.Lat, 10.Rel_TP, 11.Rel_Retry, 12.Rel_Lat
        self.observation_space = gym.spaces.Box(
            low=0.0, high=1.0, shape=(self.num_aps * 12,), dtype=np.float32
        )

        # --- INTERNAL STATE INIT ---
        self.ap_states = {}
        for ap in self.aps:
            # Initialize with default/current values from config
            self.ap_states[ap.name] = {
                'pwr': 100,
                'ch_str': "1_2412",
                'ch_num': 1,
                'band': "2.4",
                'width': "20",
                'steps_since_change': 0
            }
        
        self.step_count = 0

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.step_count = 0
        
        # Reset AP states to default or keep last (design choice)
        # Here we just zerout the steps since change
        for ap_name in self.ap_states:
            self.ap_states[ap_name]['steps_since_change'] = 0

        # Return initial dummy observation
        return np.zeros(self.observation_space.shape, dtype=np.float32), {}

    def step(self, action):
        self.step_count += 1
        print(f"[Env] STEP {self.step_count}")

        # 1. APPLY ACTIONS (Update self.ap_states and NetSim Config)
        self._apply_actions(action)

        # 2. RUN SIMULATION
        sim_success = self._run_simulation()
        if not sim_success:
            print("[Env] Simulation failed.")
            return np.zeros(self.observation_space.shape, dtype=np.float32), 0.0, True, False, {}

        # 3. COMPUTE OBSERVATION & REWARD (Using logic from scripts)
        try:
            metrics = self._load_metrics() # Loads Parquet/CSV data
            obs_vector = self._compute_observation(metrics)
            reward = self._compute_reward(metrics)
        except Exception as e:
            print(f"[Env] Error computing metrics: {e}")
            obs_vector = np.zeros(self.observation_space.shape, dtype=np.float32)
            reward = 0.0

        terminated = False
        truncated = False
        info = {
            "sim_success": sim_success,
            "raw_reward": reward
        }

        return obs_vector, reward, terminated, truncated, info

    # --- ACTION APPLICATION HELPER ---
    def _apply_actions(self, action):
        action = np.asarray(action, dtype=np.float32).flatten()
        
        total_changes = 0
        for i, ap in enumerate(self.aps):
            base = 4 * i
            # Extract actions
            p_act, band_act, width_act, ch_act = action[base:base+4]
            
            state = self.ap_states[ap.name]
            
            # --- Power ---
            new_pwr = int(np.clip(state['pwr'] + (p_act * 10), 1, 100))
            
            # --- Band ---
            new_band = "2.4" if band_act < 0.0 else "5"
            
            # --- Width ---
            widths = self.VALID_CHANNEL_WIDTHS.get(new_band, ["20"])
            w_idx = int(np.floor((width_act + 1)/2 * len(widths)))
            new_width = widths[max(0, min(w_idx, len(widths)-1))]
            
            # --- Channel ---
            ch_key = f"{new_band}_{new_width}"
            channels = self.VALID_CHANNELS.get(ch_key, self.VALID_CHANNELS["2.4_20"])
            c_idx = int(np.floor((ch_act + 1)/2 * len(channels)))
            new_ch_str = channels[max(0, min(c_idx, len(channels)-1))]
            new_ch_num = int(new_ch_str.split('_')[0])

            # Check changes
            if (new_pwr != state['pwr'] or new_band != state['band'] or 
                new_width != state['width'] or new_ch_str != state['ch_str']):
                
                total_changes += 1
                # Update Internal State
                state.update({
                    'pwr': new_pwr, 'band': new_band, 
                    'width': new_width, 'ch_str': new_ch_str, 'ch_num': new_ch_num
                })
                
                # Update NetSim XML
                try:
                    self.netsim_tool.update_parameters_for_all_connected_clients(
                        ap_name=ap.name,
                        frequency_band=new_band,
                        channel_width=new_width,
                        channel=str(new_ch_num)
                    )
                    ap.set_wireless_phy_param('TX_POWER', new_pwr)
                except:
                    pass

        if total_changes > 0:
            self.netsim_tool.save_config(self.config_path)

    # --- METRIC LOADING ---
    def _load_metrics(self):
        """Loads data from Parquet/CSV files in iopath."""
        tp_path = os.path.join(self.iopath, 'link.parquet') 
        retry_path = os.path.join(self.iopath, 'backoff.parquet')
        rssi_path = os.path.join(self.iopath, 'radio.parquet')
        
        # Fallback handling removed for brevity, assume Parquet exists as per state_space.py logic
        
        return {
            "tp": self._get_throughput_metrics(tp_path),
            "retry": self._get_retry_metrics(retry_path),
            "rssi": self._get_rssi_metrics(rssi_path),
            # Latency requires backoff (for timestamps) and link (for AP-Client mapping)
            "latency": self._get_latency_metrics(retry_path, tp_path)
        }

    def _get_throughput_metrics(self, filepath):
        if not os.path.exists(filepath): return {}
        try:
            df = pd.read_parquet(filepath)
            data_df = df[df['Packet Id'] != 0].copy()
            metrics = {}
            ap_names = [n for n in data_df['Transmitter'].unique() if 'ACCESS_POINT' in str(n).upper()]
            for ap in ap_names:
                dl = data_df[data_df['Transmitter'] == ap]['Throughput(Mbps)'].mean()
                ul = data_df[data_df['Receiver'] == ap]['Throughput(Mbps)'].mean()
                metrics[ap.upper()] = {"dl_tp": float(dl), "ul_tp": float(ul)}
            return metrics
        except: return {}

    def _get_retry_metrics(self, filepath):
        if not os.path.exists(filepath): return {}
        try:
            df = pd.read_parquet(filepath)
            data_df = df[df['PacketId'] != 0].copy()
            metrics = {}
            ap_names = [n for n in data_df['Device Name'].unique() if 'ACCESS_POINT' in str(n).upper()]
            for ap in ap_names:
                rows = data_df[data_df['Device Name'] == ap]
                metrics[ap.upper()] = len(rows[rows['RetryCount'] > 0]) / len(rows) if not rows.empty else 0.0
            return metrics
        except: return {}

    def _get_rssi_metrics(self, filepath):
        if not os.path.exists(filepath): return {}
        try:
            df = pd.read_parquet(filepath)
            metrics = {}
            transmitters = df['Transmitter Name'].unique()
            ap_names = [n for n in transmitters if 'ACCESS_POINT' in str(n).upper()]
            for ap in ap_names:
                metrics[ap.upper()] = df[df['Transmitter Name'] == ap]['Rx_Power(dBm)'].mean()
            return metrics
        except: return {}
        
    def _get_latency_metrics(self, backoff_path, link_path):
        """
        Calculates P95 Backoff Latency (Access Delay) per AP.
        Logic ported from state_space.py
        """
        if not os.path.exists(backoff_path) or not os.path.exists(link_path):
            return {}

        try:
            backoff_df = pd.read_parquet(backoff_path)
            link_df = pd.read_parquet(link_path)
            
            if backoff_df.empty or link_df.empty: return {}

            # 1. Sum Backoff Time per Packet
            packet_latency = backoff_df.groupby(["Device Name", "PacketId"])["BackOffTime"].sum().reset_index()

            # 2. Map Clients to APs (Downlink logic: AP -> Client)
            # We look for rows where AP is transmitter and Node is receiver to establish who belongs to whom
            link_dl = link_df[
                (link_df["Transmitter"].astype(str).str.upper().str.startswith("ACCESS_POINT")) & 
                (link_df["Receiver"].astype(str).str.upper().str.startswith("WIRELESS_NODE"))
            ].copy()

            if link_dl.empty: return {}

            # Create mapping: Client (Receiver) -> AP (Transmitter)
            mapping = link_dl.groupby(["Receiver", "Transmitter"]).size().reset_index(name="cnt")
            mapping = mapping.sort_values("cnt", ascending=False).drop_duplicates("Receiver")
            mapping = mapping[["Receiver", "Transmitter"]].rename(
                columns={"Receiver": "Device Name", "Transmitter": "AP"}
            )

            # 3. Merge & Compute P95
            merged = pd.merge(packet_latency, mapping, on="Device Name", how="inner")
            if merged.empty: return {}

            per_ap_p95 = merged.groupby("AP")["BackOffTime"].quantile(0.95).reset_index()
            
            metrics = {}
            for _, row in per_ap_p95.iterrows():
                metrics[row["AP"].upper()] = float(row["BackOffTime"])
            
            return metrics
        except:
            return {}

    # --- OBSERVATION & REWARD COMPUTATION ---
    def _compute_observation(self, metrics):
        """
        Constructs the 12-element observation vector per AP.
        Syncs with state_space.py logic.
        """
        tp_data = metrics["tp"]
        retry_data = metrics["retry"]
        rssi_data = metrics["rssi"]
        latency_data = metrics["latency"]
        
        # Globals for relative features
        total_network_tp = sum(d['dl_tp'] + d['ul_tp'] for d in tp_data.values())
        if total_network_tp == 0: total_network_tp = 1.0
        
        avg_network_retry = np.mean(list(retry_data.values())) if retry_data else 1.0
        if avg_network_retry == 0: avg_network_retry = 1.0

        avg_network_latency = np.mean(list(latency_data.values())) if latency_data else 1.0
        if avg_network_latency == 0: avg_network_latency = 1.0

        features_flat = []
        
        # Sort to ensure consistent order matching actions
        sorted_aps = sorted(self.aps, key=lambda x: x.name)
        
        for ap in sorted_aps:
            name_key = ap.name.upper()
            state = self.ap_states[ap.name]
            
            # --- Config Features (4) ---
            tx_norm = state['pwr'] / MAX_POWER_DBM
            band_idx = 1.0 if state['band'] == '5' else 0.0
            width_idx = {"20":0, "40":1, "80":2, "160":3}.get(state['width'], 0) / 3.0
            
            # Freq Norm
            limits = BAND_LIMITS['5'] if band_idx == 1.0 else BAND_LIMITS['2.4']
            try: freq = int(state['ch_str'].split('_')[1])
            except: freq = limits['min']
            freq_norm = max(0.0, min(1.0, (freq - limits['min']) / (limits['max'] - limits['min'])))

            # --- Dynamic Features (5) ---
            stats = tp_data.get(name_key, {"dl_tp": 0, "ul_tp": 0})
            dl_norm = min(1.0, stats['dl_tp'] / MAX_THROUGHPUT_MBPS)
            ul_norm = min(1.0, stats['ul_tp'] / MAX_THROUGHPUT_MBPS)
            
            raw_rssi = rssi_data.get(name_key, RSSI_MIN)
            rssi_norm = max(0.0, min(1.0, (raw_rssi - RSSI_MIN) / (RSSI_MAX - RSSI_MIN)))
            
            retry_norm = retry_data.get(name_key, 0.0)
            
            raw_lat = latency_data.get(name_key, 0.0)
            lat_norm = min(1.0, raw_lat / MAX_LATENCY_US)
            
            # --- Relative Features (3) ---
            rel_tp = min(1.0, (stats['dl_tp'] + stats['ul_tp']) / total_network_tp)
            rel_retry = min(1.0, retry_norm / avg_network_retry)
            rel_lat = min(1.0, raw_lat / avg_network_latency)

            features_flat.extend([
                tx_norm, band_idx, width_idx, freq_norm,
                dl_norm, ul_norm, rssi_norm, retry_norm, lat_norm,
                rel_tp, rel_retry, rel_lat
            ])
            
        return np.array(features_flat, dtype=np.float32)

    def _compute_reward(self, metrics):
        """Replaces calculate_step_reward from reward.py"""
        tp_data = metrics["tp"]
        retry_data = metrics["retry"]
        latency_data = metrics["latency"]
        
        total_reward = 0.0
        count = 0
        
        # Unique APs found in any metric
        all_ap_keys = set(tp_data.keys()) | set(retry_data.keys()) | set(latency_data.keys())
        
        for ap_key in all_ap_keys:
            tput = tp_data.get(ap_key, {"dl_tp": 0.0})["dl_tp"]
            lat = latency_data.get(ap_key, 0.0)
            retry = retry_data.get(ap_key, 0.0)
            
            norm_tput = min(1.0, tput / MAX_THROUGHPUT_MBPS)
            norm_lat = min(1.0, lat / MAX_LATENCY_US)
            norm_retry = min(1.0, retry)
            
            ap_reward = (W_TPUT * norm_tput) - (W_LAT * norm_lat) - (W_RETRY * norm_retry)
            total_reward += ap_reward
            count += 1
            
        return (total_reward / count) if count > 0 else 0.0

    def _run_simulation(self):
        ret_code, _, _ = run_netsim_cli(
            netsimcore_exe=os.path.join(self.app_path, "NetSimCore.exe"),
            apppath=self.app_path,
            iopath=self.iopath,
            license_path=self.license_path,
            show_cmd=False
        )
        return (ret_code == 0)