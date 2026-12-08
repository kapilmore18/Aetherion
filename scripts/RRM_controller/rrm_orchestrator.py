import gymnasium as gym
import numpy as np
import pandas as pd
import os
import csv
import json
import pickle
import torch
import torch.nn as nn
import wandb
from datetime import datetime
from copy import deepcopy

# --- ASSUMED EXTERNAL IMPORTS ---
from v3 import NetSimConfig, run_netsim_cli
from action_interpreter import ActionInterpreter
from policy_engine import PolicyGuardrails
from kpi_tracker import KPITracker
from agent import PreTrainedRLAgent
import reward as reward_module

# --- EXPLAINABILITY IMPORTS ---
try:
    from explainer import MultiAPExplainer
    from causal_model import CausalOutcomePredictor
    from inference_utils import generate_arista_reason_code 
except ImportError:
    print("[Warning] 'explainer.py' not found. Explainability disabled.")
    class MultiAPExplainer: pass
    class CausalOutcomePredictor: pass
    def generate_arista_reason_code(*args, **kwargs): return "Explanation models not available."

# ==========================================
# 1. LOGGING & PREPROCESSING
# ==========================================

class MasterLogger:
    def __init__(self, log_dir):
        self.log_dir = log_dir
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir, exist_ok=True)
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.filepath = os.path.join(self.log_dir, f"Master_RRM_Log_{timestamp}.csv")
        
        self.headers = [
            "Timestamp", "Step", "Profile", "Step_Reward", 
            "Critic_Loss", "Actor_Loss", "Alpha_Loss", "Alpha_Value", "CQL_Loss", 
            "AP_Name", "Tx_Power", "Channel", "Band", 
            "DL_Throughput", "UL_Throughput", "Latency", "Retry_Rate", "RSSI",
            "Norm_DL_Tput", "Norm_UL_Tput", "Norm_RSSI", "Norm_Retry", "Norm_Latency",
            "Rel_Tput", "Rel_Retry", "Rel_Latency",
            "SLO_Type", "SLO_Violated", "Guardrail_Enforced", "Guardrail_Action", "Config_Churn", "Action_Explanation" 
        ]
        
        with open(self.filepath, mode='w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(self.headers)

    def log_step_metrics(self, step_rows):
        timestamp = datetime.now().strftime("%H:%M:%S")
        with open(self.filepath, mode='a', newline='') as f:
            writer = csv.writer(f)
            for row_data in step_rows:
                csv_row = [
                    timestamp,
                    row_data.get("Step"),
                    row_data.get("Profile"),
                    f"{row_data.get('Step_Reward', 0):.4f}",
                    f"{row_data.get('Critic_Loss', 0):.6f}",
                    f"{row_data.get('Actor_Loss', 0):.6f}",
                    f"{row_data.get('Alpha_Loss', 0):.6f}",
                    f"{row_data.get('Alpha_Value', 0):.6f}",
                    f"{row_data.get('CQL_Loss', 0):.6f}",
                    row_data.get("AP_Name"),
                    row_data.get("Tx_Power"),
                    row_data.get("Channel"),
                    row_data.get("Band"),
                    f"{row_data.get('DL_Throughput', 0):.2f}",
                    f"{row_data.get('UL_Throughput', 0):.2f}",
                    f"{row_data.get('Latency', 0):.2f}",
                    f"{row_data.get('Retry_Rate', 0):.4f}",
                    f"{row_data.get('RSSI', -95):.1f}",
                    f"{row_data.get('Norm_DL_Tput', 0):.4f}",
                    f"{row_data.get('Norm_UL_Tput', 0):.4f}",
                    f"{row_data.get('Norm_RSSI', 0):.4f}",
                    f"{row_data.get('Norm_Retry', 0):.4f}",
                    f"{row_data.get('Norm_Latency', 0):.4f}",
                    f"{row_data.get('Rel_Tput', 0):.4f}",
                    f"{row_data.get('Rel_Retry', 0):.4f}",
                    f"{row_data.get('Rel_Latency', 0):.4f}",
                    row_data.get("SLO_Type", "N/A"),
                    str(row_data.get("SLO_Violated", False)).upper(),
                    str(row_data.get("Guardrail_Enforced", False)).upper(),
                    row_data.get("Guardrail_Action", "None"),
                    row_data.get("Config_Churn", 0),
                    row_data.get("Action_Explanation", "N/A")
                ]
                writer.writerow(csv_row)

class LogPreprocessor:
    def __init__(self, raw_log_dir, output_dir):
        self.raw_log_dir = raw_log_dir
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)
        self.history_file = os.path.join(self.output_dir, "Processed_Metrics_History.json")
        if not os.path.exists(self.history_file):
            with open(self.history_file, 'w') as f: json.dump({}, f)

    def process_and_save(self, step_number, aps_list):
        link_log = os.path.join(self.raw_log_dir, "Link_Packet_Log.csv")
        backoff_log = os.path.join(self.raw_log_dir, "IEEE802_11_Backofflog.csv")
        radio_log = os.path.join(self.raw_log_dir, "IEEE_802_11_Radio_Measurements_Log.csv")

        metrics = {"tput": {}, "retry": {}, "latency": {}, "rssi": {}}
        
        # --- A. THROUGHPUT ---
        if os.path.exists(link_log):
            try:
                df = pd.read_csv(link_log)
                tx_col = 'Transmitter' if 'Transmitter' in df.columns else 'Source'
                rx_col = 'Receiver' if 'Receiver' in df.columns else 'Destination'
                pid_col = 'Packet Id' if 'Packet Id' in df.columns else 'PacketId'
                if pid_col in df.columns: data_df = df[df[pid_col] != 0].copy()
                else: data_df = df.copy()

                if not data_df.empty:
                    data_df['TX_UPPER'] = data_df[tx_col].astype(str).str.upper()
                    data_df['RX_UPPER'] = data_df[rx_col].astype(str).str.upper()
                    for ap in aps_list:
                        ap_name_upper = ap.name.upper()
                        dl_val = data_df[data_df['TX_UPPER'] == ap_name_upper]['Throughput(Mbps)'].mean()
                        ul_val = data_df[data_df['RX_UPPER'] == ap_name_upper]['Throughput(Mbps)'].mean()
                        metrics["tput"][ap.name] = {
                            "dl_tp": float(dl_val) if not pd.isna(dl_val) else 0.0,
                            "ul_tp": float(ul_val) if not pd.isna(ul_val) else 0.0
                        }
            except Exception: pass

        # --- B. RETRY & LATENCY ---
        if os.path.exists(backoff_log):
            try:
                df = pd.read_csv(backoff_log)
                pid_col = 'Packet Id' if 'Packet Id' in df.columns else 'PacketId'
                if pid_col in df.columns:
                    data_df = df[df[pid_col] != 0].copy()
                    data_df['DEV_UPPER'] = data_df['Device Name'].astype(str).str.upper()
                    for ap in aps_list:
                        ap_name_upper = ap.name.upper()
                        ap_rows = data_df[data_df['DEV_UPPER'] == ap_name_upper]
                        if not ap_rows.empty:
                            if 'RetryCount' in ap_rows.columns:
                                retry_rate = float(len(ap_rows[ap_rows['RetryCount'] > 0]) / len(ap_rows))
                                metrics["retry"][ap.name] = retry_rate
                            else: metrics["retry"][ap.name] = 0.0
                            if 'BackOffTime' in ap_rows.columns:
                                metrics["latency"][ap.name] = float(ap_rows['BackOffTime'].mean())
                            else: metrics["latency"][ap.name] = 0.0
                        else:
                            metrics["retry"][ap.name] = 0.0; metrics["latency"][ap.name] = 0.0
            except Exception: pass

        # --- C. RSSI ---
        if os.path.exists(radio_log):
            try:
                df = pd.read_csv(radio_log)
                tx_name_col = 'Transmitter Name' if 'Transmitter Name' in df.columns else 'Transmitter'
                df['TX_UPPER'] = df[tx_name_col].astype(str).str.upper()
                for ap in aps_list:
                    ap_name_upper = ap.name.upper()
                    ap_rows = df[df['TX_UPPER'] == ap_name_upper]
                    if not ap_rows.empty and 'Rx_Power(dBm)' in df.columns:
                        metrics["rssi"][ap.name] = float(ap_rows['Rx_Power(dBm)'].mean())
                    else: metrics["rssi"][ap.name] = -95.0
            except Exception: pass

        # --- D. FILL DEFAULTS & SAVE ---
        for ap in aps_list:
            if ap.name not in metrics["tput"]: metrics["tput"][ap.name] = {"dl_tp": 0.0, "ul_tp": 0.0}
            if ap.name not in metrics["retry"]: metrics["retry"][ap.name] = 0.0
            if ap.name not in metrics["latency"]: metrics["latency"][ap.name] = 0.0
            if ap.name not in metrics["rssi"]: metrics["rssi"][ap.name] = -95.0

        try:
            with open(self.history_file, 'r') as f: history_data = json.load(f)
            history_data[f"step_{step_number}"] = metrics
            with open(self.history_file, 'w') as f: json.dump(history_data, f, indent=4)
        except Exception: pass
        return metrics

# ==========================================
# 2. INTERNAL ENVIRONMENT DEFINITION
# ==========================================

class NetSimGlobalEnv(gym.Env):
    def __init__(self, config_path, app_path, iopath, license_path):
        super(NetSimGlobalEnv, self).__init__()
        self.config_path = config_path
        self.app_path = app_path
        self.iopath =  iopath 
        self.license_path = license_path
        
        self.log_dir = os.path.join(self.iopath, "log")
        if not os.path.exists(self.log_dir): os.makedirs(self.log_dir, exist_ok=True)
            
        preproc_path = os.path.join(os.getcwd(), "preprocessed_outputs")
        self.preprocessor = LogPreprocessor(self.log_dir, preproc_path)

        self.netsim_tool = NetSimConfig(self.config_path)
        self.aps = self.netsim_tool.get_all_access_points()
        self.num_aps = len(self.aps)
        
        self.interpreter = ActionInterpreter() 

        self.STATE_FEATS_PER_AP = 12
        self.ACTION_FEATS_PER_AP = 4
        self.action_space = gym.spaces.Box(low=-1.0, high=1.0, 
                                           shape=(self.num_aps * self.ACTION_FEATS_PER_AP,), dtype=np.float32)
        self.observation_space = gym.spaces.Box(low=0.0, high=1.0, 
                                                shape=(self.num_aps * self.STATE_FEATS_PER_AP,), dtype=np.float32)

        self.ap_states = {}
        for ap in self.aps:
            self.ap_states[ap.name] = {'pwr': 20, 'ch_str': "36_5180", 'ch_num': 36, 'band': "5", 'width': "20"}

        self.step_count = 0
        self.EPISODE_LENGTH = 100 
        self.MAX_THROUGHPUT_MBPS = 20.0
        self.MAX_LATENCY_US = 20000.0 
        self.RSSI_MIN = -95.0
        self.RSSI_MAX = -30.0

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.step_count = 0
        print("\n[Env] Running Baseline Simulation (Reset)...")
        self._run_simulation()
        metrics = self.preprocessor.process_and_save(0, self.aps)
        obs = self._build_observation(metrics)
        return np.nan_to_num(obs, nan=0.0), {}

    def step(self, action):
        self.step_count += 1
        print(f"\n[NetSim] Step {self.step_count}/{self.EPISODE_LENGTH}...", end=" ", flush=True)

        total_changes = 0
        applied_configs = {}
        current_states_list = [self.ap_states[ap.name] for ap in self.aps]
        decoded_actions = self.interpreter.decode_action(action, current_states_list, self.num_aps)

        for i, ap in enumerate(self.aps):
            new_config = decoded_actions[i]
            current_state = self.ap_states[ap.name]
            
            # --- Power Check ---
            # Use 'power' from decoded_actions and map to 'pwr' in internal state
            new_pwr = new_config.get('power', 20) 
            if new_pwr != current_state['pwr']:
                total_changes += 1
                current_state['pwr'] = new_pwr
                success = ap.set_wireless_phy_param("TX_POWER", new_pwr)
                if not success: ap.set_wireless_phy_param("Tx_Power", new_pwr) 

            # --- Channel/Band/Width Check ---
            if (new_config['band'] != current_state['band'] or 
                new_config['width'] != current_state['width'] or 
                new_config['channel_str'] != current_state['ch_str']):
                
                total_changes += 1
                current_state['band'] = new_config['band']
                current_state['width'] = new_config['width']
                current_state['ch_num'] = new_config['channel']
                current_state['ch_str'] = new_config['channel_str']
                
                self.netsim_tool.update_parameters_for_all_connected_clients(
                    ap_name=ap.name,
                    frequency_band=new_config['band'],
                    channel_width=new_config['width'], 
                    channel=str(new_config['channel'])
                )
                
            # Store the resulting state with common keys for Safeguard/PolicyEngine
            applied_configs[ap.name] = {
                'power': current_state['pwr'],
                'pwr': current_state['pwr'], # Keep compatibility
                'band': current_state['band'],
                'width': current_state['width'],
                'channel': current_state['ch_num'],
                'ch_num': current_state['ch_num'], # Keep compatibility
                'channel_str': current_state['ch_str'],
                'ch_str': current_state['ch_str'] # Keep compatibility
            }


        if total_changes > 0:
            print(" Saving new config...", end="")
            self.netsim_tool.save_config(self.config_path)

        sim_success = self._run_simulation()
        metrics = self.preprocessor.process_and_save(self.step_count, self.aps)
        obs = self._build_observation(metrics)
        
        info = {
            "sim_success": sim_success, 
            "configs": applied_configs,
            "metrics": metrics
        }
        truncated = (self.step_count >= self.EPISODE_LENGTH)
        print("Done.")
        return np.nan_to_num(obs, nan=0.0), 0.0, False, truncated, info
    
    def _run_simulation(self):
        if os.path.exists(self.log_dir):
            for f in os.listdir(self.log_dir):
                if f.endswith(".csv"):
                    try: os.remove(os.path.join(self.log_dir, f))
                    except: pass
        
        ret_code, _, _ = run_netsim_cli(
            netsimcore_exe=os.path.join(self.app_path, "NetSimCore.exe"),
            apppath=self.app_path,
            iopath=self.iopath,
            license_path=self.license_path,
            show_cmd=False
        )
        return (ret_code == 0)

    def _build_observation(self, metrics):
        tp_data = metrics["tput"]
        retry_data = metrics["retry"]
        lat_data = metrics["latency"]
        rssi_data = metrics["rssi"]

        total_net_tp = sum([d.get('dl_tp', 0) + d.get('ul_tp', 0) for d in tp_data.values()])
        total_net_tp = total_net_tp if total_net_tp > 0 else 1.0
        avg_net_retry = np.mean(list(retry_data.values())) if retry_data else 1.0
        avg_net_lat = np.mean(list(lat_data.values())) if lat_data else 1.0
        if avg_net_retry == 0: avg_net_retry = 1.0
        if avg_net_lat == 0: avg_net_lat = 1.0

        features = []
        sorted_aps = sorted(self.aps, key=lambda x: x.name)

        for ap in sorted_aps:
            name = ap.name
            state = self.ap_states.get(name, {})
            
            tx_power_norm = state.get('pwr', 0) / 100.0
            band_idx = 1.0 if state.get('band') == '5' else 0.0 
            width_idx = 0.5 
            freq_norm = (state.get('ch_num', 36) - 1.0) / 165.0
            
            tps = tp_data.get(name, {"dl_tp": 0.0, "ul_tp": 0.0})
            dl_norm = min(1.0, tps['dl_tp'] / self.MAX_THROUGHPUT_MBPS)
            ul_norm = min(1.0, tps['ul_tp'] / self.MAX_THROUGHPUT_MBPS)
            
            rssi_val = rssi_data.get(name, self.RSSI_MIN)
            rssi_norm = max(0.0, min(1.0, (rssi_val - self.RSSI_MIN)/(self.RSSI_MAX - self.RSSI_MIN)))
            retry_norm = retry_data.get(name, 0.0) 
            lat_val = lat_data.get(name, 0.0)
            lat_norm = min(1.0, lat_val / self.MAX_LATENCY_US)
            
            ap_total_tp = tps['dl_tp'] + tps['ul_tp']
            rel_tp = min(1.0, ap_total_tp / total_net_tp)
            rel_retry = min(1.0, retry_norm / avg_net_retry)
            rel_lat = min(1.0, lat_val / avg_net_lat)
            
            features.extend([
                tx_power_norm, band_idx, width_idx, freq_norm,
                dl_norm, ul_norm, rssi_norm, retry_norm, lat_norm,
                rel_tp, rel_retry, rel_lat
            ])
            
        return np.array(features, dtype=np.float32)

# ==========================================
# 3. PERFORMANCE SAFEGUARD (ROLLBACK) 
# ==========================================

class PerformanceSafeguard:
    """
    Implements a fail-safe mechanism: if current performance drops critically 
    below a baseline (e.g., 50% drop in aggregate QoE), it triggers a full rollback 
    to the last known good configuration.
    """
    def __init__(self, num_aps):
        self.num_aps = num_aps
        # Dictionary storing the configurations from the last known good step
        self.last_good_configs = {} 
        self.baseline_qoe = 0.0 # Initial baseline QoE (will be set after step 0)
        self.last_good_step = 0
        self.QOE_CRITICAL_DROP_THRESHOLD = 0.50 # If QoE drops by 50% of the baseline
        self.MAX_THROUGHPUT_MBPS = 20.0
        self.MAX_LATENCY_US = 20000.0
        
    def _calculate_qoe(self, tput_data, latency_data):
        avg_tput = np.mean([d['dl_tp'] for d in tput_data.values()]) if tput_data else 0.0
        avg_lat = np.mean(list(latency_data.values())) if latency_data else 0.0
        
        # Normalized QoE calculation (matches kpi_tracker logic)
        norm_tput = min(1.0, avg_tput / 25.0) # Using kpi_tracker's max_tput=25.0 for QoE
        norm_lat = min(1.0, avg_lat / 30000.0) # Using kpi_tracker's max_lat=30000.0 for QoE
        qoe_score = 0.6 * norm_tput + 0.4 * (1.0 - norm_lat)
        return qoe_score

    def check_and_update(self, step, current_metrics, applied_configs):
        current_qoe = self._calculate_qoe(current_metrics["tput"], current_metrics["latency"])
        
        if step == 0:
            self.baseline_qoe = current_qoe
            self.last_good_configs = deepcopy(applied_configs)
            self.last_good_step = 0
            return False, "N/A" # No rollback

        # CRITICAL FAILURE Check
        # Check if performance dropped significantly below the best QoE seen so far.
        if self.baseline_qoe > 0 and current_qoe < self.baseline_qoe * self.QOE_CRITICAL_DROP_THRESHOLD:
            # CRITICAL FAILURE detected
            return True, "CRITICAL_QOE_FAIL"
        
        # If QoE improved or held steady, update the "last good" state
        if current_qoe >= self.baseline_qoe:
            self.baseline_qoe = current_qoe
            self.last_good_configs = deepcopy(applied_configs)
            self.last_good_step = step
            return False, "None"
        
        # If performance dropped but not critically, keep the old good config
        return False, "None"
            
    def get_rollback_config(self):
        # Normalize the stored config keys to match NetSimConfig.update_parameters_for_all_connected_clients
        rollback_configs_for_env = {}
        for ap_name, config in self.last_good_configs.items():
            rollback_configs_for_env[ap_name] = {
                'power': config.get('power', config.get('pwr', 20)),
                'pwr': config.get('power', config.get('pwr', 20)),
                'ch_str': config.get('channel_str', config.get('ch_str', "36_5180")),
                'ch_num': config.get('channel', config.get('ch_num', 36)),
                'band': config.get('band', '5'),
                'width': config.get('width', '20')
            }
        return rollback_configs_for_env, self.last_good_step


# ==========================================
# 4. REAL-TIME ORCHESTRATOR
# ==========================================

class RealTimeOrchestrator:
    def __init__(self, config_path, app_path, iopath, license_path, checkpoint_path, use_gnn=False, gnn_dim=8, use_guardrails=True):
        print("[Init] Setting up Real-Time RRM System with Online Fine-Tuning...")
        
        self.use_guardrails = use_guardrails 
        
        wandb.login(key="API_KEY")
        self.run_name = f"RRM_Live_{datetime.now().strftime('%Y%m%d_%H%M')}"
        wandb.init(
            project="Arista-NetSim-RRM", 
            name=self.run_name,
            config={
                "episode_steps": 100,
                "profile": "HIGH_THROUGHPUT",
                "checkpoint": checkpoint_path,
                "use_gnn": use_gnn,
                "use_guardrails": use_guardrails
            }
        )
        
        self.use_gnn = use_gnn
        self.gnn_dim = gnn_dim if use_gnn else 0
        
        self.env = NetSimGlobalEnv(config_path, app_path, iopath, license_path)
        self.num_aps = self.env.num_aps
        
        self.interpreter = ActionInterpreter()
        self.policy_engine = PolicyGuardrails()
        self.kpi_tracker = KPITracker()
        self.safeguard = PerformanceSafeguard(self.num_aps) # RE-INTRODUCED
        
        self.agent = PreTrainedRLAgent(checkpoint_path, self.num_aps)
        self.logger = MasterLogger(log_dir=os.path.join(os.getcwd(), "Master_Logs"))
        
        # --- ROBUST MODEL LOADING ---
        script_dir = os.path.dirname(os.path.abspath(__file__))
        EXPLAINER_MODEL_PATH = os.path.join(script_dir, "arista_explainer.pkl")
        PREDICTOR_MODEL_PATH = os.path.join(script_dir, "arista_predictor.pkl")

        print(f"--- Loading Explainability Models from: {script_dir} ---")
        
        self.explainer = None
        self.predictor = None

        if os.path.exists(EXPLAINER_MODEL_PATH) and os.path.exists(PREDICTOR_MODEL_PATH):
            try:
                with open(EXPLAINER_MODEL_PATH, "rb") as f:
                    self.explainer = pickle.load(f)
                    print(f"[Init] Loaded Explainer: {type(self.explainer).__name__}")
                
                # --- AUTO-CORRECTION LOGIC ---
                try:
                    actual_features = self.explainer.model.n_features_in_
                    if actual_features % 12 == 0:
                         detected_aps = actual_features // 12
                         print(f"[Init] Correction: Assuming GNN_DIM=0. Detected {detected_aps} APs.")
                         self.explainer.gnn_dim = 0
                         self.explainer.features_per_ap = 12
                         self.explainer.state_per_ap = 12
                         self.explainer.num_aps = detected_aps
                    elif actual_features % 20 == 0:
                         detected_aps = actual_features // 20
                         print(f"[Init] Correction: Assuming GNN_DIM=8. Detected {detected_aps} APs.")
                         self.explainer.gnn_dim = 8
                         self.explainer.features_per_ap = 12
                         self.explainer.state_per_ap = 20
                         self.explainer.num_aps = detected_aps
                    else:
                         print(f"[Init] CRITICAL: Could not auto-resolve feature mapping for {actual_features} features.")
                except AttributeError:
                    print("[Init] Warning: Could not inspect n_features_in_ (Sklearn version might be old).")

                with open(PREDICTOR_MODEL_PATH, "rb") as f:
                    self.predictor = pickle.load(f)
                    print(f"[Init] Loaded Predictor: {type(self.predictor).__name__}")

            except Exception as e:
                print(f"[Init] Error loading models: {e}")
                self.explainer = None
                self.predictor = None
        else:
            print("[Init] Explainability models NOT found (skipping features).")
        
        self.prev_raw_action = None
        self.last_step_configs = {} 

    def get_gnn_embeddings(self):
        return np.zeros(self.num_aps * self.gnn_dim)

    def run_loop(self, steps=10, profile="DEFAULT"):
        wandb.config.update({"profile": profile, "steps": steps}, allow_val_change=True)
        
        print(f"\n[Start] Real-Time Optimization Loop ({steps} steps) with Online Fine-Tuning.")
        if not self.use_guardrails:
             print("[WARNING] Guardrails are DISABLED. Raw agent actions will be applied.")

        obs, _ = self.env.reset()
        
        for step in range(1, steps + 1):
            
            if isinstance(obs, tuple): obs = obs[0]
            obs_flat = obs.flatten()

            if self.use_gnn:
                gnn_embed = self.get_gnn_embeddings()
                full_state = np.concatenate([obs_flat, gnn_embed])
            else:
                full_state = obs_flat
            
            raw_action = self.agent.get_action(full_state, eval_mode=False) 
            
            current_ap_states = [self.env.ap_states[ap.name] for ap in self.env.aps]
            phys_actions = self.interpreter.decode_action(raw_action, current_ap_states, self.num_aps)
            
            # --- GUARDRAIL TOGGLE LOGIC ---
            violations = []
            if self.use_guardrails:
                safe_phys_actions, violations = self.policy_engine.apply_guardrails(phys_actions, obs_flat, step, profile)
                ap_violation_map = {}
                for v in violations:
                    parts = v.split(":", 1)
                    if len(parts) == 2:
                        try:
                            idx = int(parts[0].split("_")[1])
                            ap_violation_map[idx] = parts[1].strip()
                        except: pass

                if violations: print(f"  [Guardrails] Fixed {len(violations)} violations.")
                else: print("  [Guardrails] Actions Approved.")
            else:
                safe_phys_actions = phys_actions
                ap_violation_map = {}
                print("  [Guardrails] Disabled (Bypassed).")
            # ------------------------------
            
            # --- CALCULATE CONFIG CHURN (Changes vs Last Step) ---
            churn_count = 0
            for i, act in enumerate(safe_phys_actions):
                ap_name = self.env.aps[i].name 
                prev = self.last_step_configs.get(ap_name) # Safely get previous config

                # Standardize keys for comparison
                act_power = act.get('power', act.get('pwr', 0))
                act_channel = act.get('channel')
                act_width = act.get('width')
                act_band = act.get('band')

                if prev:
                    prev_power = prev.get('power', prev.get('pwr', 0))
                    prev_channel = prev.get('channel')
                    prev_width = prev.get('width')
                    prev_band = prev.get('band')
                    
                    if (act_power != prev_power or 
                        act_channel != prev_channel or 
                        act_width != prev_width or 
                        act_band != prev_band):
                        churn_count += 1
                else:
                    churn_count += 1 # First step counts as change
                
                # Update history for next time
                self.last_step_configs[ap_name] = deepcopy(act)

            print(f" [Churn] {churn_count} APs changed this step.")
            # -----------------------------------------------------

            safe_raw_action = self.interpreter.encode_action(safe_phys_actions, current_ap_states)
            
            step_reasons = {}
            if self.explainer:
                prev = self.prev_raw_action if self.prev_raw_action is not None else np.zeros_like(safe_raw_action)
                active_num_aps = getattr(self.explainer, 'num_aps', self.num_aps)
                for i in range(min(self.num_aps, active_num_aps)):
                    try:
                        reason = generate_arista_reason_code(
                            ap_idx=i, state=full_state, action=safe_raw_action,
                            prev_action=prev, explainer=self.explainer, predictor=self.predictor
                        )
                        step_reasons[f"AP_{i+1}"] = reason
                    except Exception as e: step_reasons[f"AP_{i+1}"] = f"Error: {str(e)}"
            else:
                for i in range(self.num_aps): step_reasons[f"AP_{i+1}"] = "Model not loaded"

            # === EXECUTE ACTION ===
            next_obs, _, _, _, info = self.env.step(safe_raw_action)
            real_metrics = info['metrics']
            applied_configs = info['configs']
            
            # --- 1. Calculate Base Reward ---
            step_reward = reward_module.calculate_step_reward(
                real_metrics["tput"], real_metrics["retry"], real_metrics["latency"], profile_name=profile
            )

            # --- 2. Check SLO Compliance & Apply Explicit Penalty ---
            any_violated = False
            slo_type = "N/A"
            for ap in self.env.aps:
                name = ap.name
                tput_data = real_metrics['tput'].get(name, {'dl_tp': 0.0, 'ul_tp': 0.0})
                total_tp = tput_data.get('dl_tp', 0.0) + tput_data.get('ul_tp', 0.0)
                lat = real_metrics['latency'].get(name, 0.0)
                retry = real_metrics['retry'].get(name, 0.0)
                
                # Check for violation using the PolicyEngine's logic
                slo_type, slo_violated = self.policy_engine.check_slo_compliance(profile, total_tp, lat, retry)
                if slo_violated:
                    any_violated = True
                    break
            
            SLO_PENALTY = -3.0 # Tunable negative penalty
            guardrail_action = "None"
            
            if any_violated:
                print(f"  [Reward] SLO VIOLATION DETECTED. Applying penalty of {SLO_PENALTY:.2f}")
                step_reward += SLO_PENALTY
            # =======================================================
            
            # --- 3. PERFORMANCE SAFEGUARD (ROLLBACK CHECK) ---
            should_rollback, fail_type = self.safeguard.check_and_update(
                step, real_metrics, applied_configs
            )

            if should_rollback:
                guardrail_action = fail_type
                rollback_configs, rollback_step = self.safeguard.get_rollback_config()
                print(f"  [CRITICAL FAIL] Rolling back config to Step {rollback_step}. State reset.")
                
                # Force environment to adopt the last known good configuration
                for ap in self.env.aps:
                    ap_name = ap.name
                    cfg = rollback_configs[ap_name]
                    # This simulates a rollback by updating the env's internal state
                    self.env.ap_states[ap_name] = deepcopy(cfg)
                    
                    # Update the XML config to the rollback state
                    success = ap.set_wireless_phy_param("TX_POWER", cfg['pwr'])
                    if not success: ap.set_wireless_phy_param("Tx_Power", cfg['pwr']) 
                    self.env.netsim_tool.update_parameters_for_all_connected_clients(
                        ap_name=ap_name,
                        frequency_band=cfg['band'],
                        channel_width=cfg['width'], 
                        channel=str(cfg['ch_num'])
                    )

                self.env.netsim_tool.save_config(self.env.config_path)
                
                # Resync PolicyGuardrails internal history to match the rollback state
                self.policy_engine.sync_states(rollback_configs, rollback_step)
                
                # Rerun simulation with the rolled-back config to get a fresh, safer state
                print("  [CRITICAL FAIL] Re-running simulation with rollback config...")
                sim_success = self.env._run_simulation()
                # Process metrics again for the safe state
                real_metrics = self.env.preprocessor.process_and_save(step, self.env.aps)
                next_obs = self.env._build_observation(real_metrics) 
                
                # Assign a severe penalty for the failure event itself
                step_reward = -10.0
            
            # ==============================================

            if isinstance(next_obs, tuple): next_obs = next_obs[0]
            next_obs_flat = next_obs.flatten()
            
            if self.use_gnn:
                next_gnn_embed = self.get_gnn_embeddings()
                next_state = np.concatenate([next_obs_flat, next_gnn_embed])
            else:
                next_state = next_obs_flat

            self.agent.remember(full_state, safe_raw_action, step_reward, next_state, done=False)
            
            loss_dict = self.agent.train_step(batch_size=32)
            if not isinstance(loss_dict, dict):
                 loss_dict = {"critic_loss": 0.0, "actor_loss": 0.0, "alpha_loss": 0.0, "alpha_value": 0.0, "cql_loss": 0.0}

            wandb.log({
                "Step": step, "Reward": step_reward,
                "Critic_Loss": loss_dict["critic_loss"], "Actor_Loss": loss_dict["actor_loss"],
                "Alpha_Loss": loss_dict["alpha_loss"], "Alpha_Value": loss_dict["alpha_value"],
                "CQL_Loss": loss_dict["cql_loss"]
            })
            
            print(f"  [Learning] Reward: {step_reward:.4f} | Critic: {loss_dict['critic_loss']:.4f}")

            rows_to_log = []
            
            for i, ap in enumerate(self.env.aps):
                name = ap.name
                # Use env.ap_states for the latest state after step execution (or rollback)
                cfg = self.env.ap_states.get(name, {}) 
                
                tput_data = real_metrics['tput'].get(name, {'dl_tp': 0.0, 'ul_tp': 0.0})
                total_tp = tput_data.get('dl_tp', 0.0) + tput_data.get('ul_tp', 0.0)
                lat = real_metrics['latency'].get(name, 0.0)
                retry = real_metrics['retry'].get(name, 0.0)
                rssi = real_metrics['rssi'].get(name, -95.0)
                
                # Re-check SLO compliance for logging (using the final state metrics)
                slo_type_log, slo_violated_log = self.policy_engine.check_slo_compliance(profile, total_tp, lat, retry)
                
                feat_start = i * 12
                feat_end = (i + 1) * 12
                if feat_end <= len(next_obs_flat): ap_feats = next_obs_flat[feat_start:feat_end]
                else: ap_feats = np.zeros(12)

                ap_violation_text = ap_violation_map.get(i, "None")
                
                # Check if any guardrail was enforced for this AP, or if a global rollback occurred
                guardrail_active = ap_violation_text != "None" or (guardrail_action != "None" and guardrail_action != "N/A")
                
                rows_to_log.append({
                    "Step": step, "Profile": profile, "Step_Reward": step_reward, 
                    "Critic_Loss": loss_dict["critic_loss"], "Actor_Loss": loss_dict["actor_loss"],
                    "Alpha_Loss": loss_dict["alpha_loss"], "Alpha_Value": loss_dict["alpha_value"], "CQL_Loss": loss_dict["cql_loss"],
                    "AP_Name": name, 
                    "Tx_Power": cfg.get('pwr'), # Logging 'pwr' from env state
                    "Channel": cfg.get('ch_str'), "Band": cfg.get('band'),
                    "DL_Throughput": tput_data.get('dl_tp', 0.0), "UL_Throughput": tput_data.get('ul_tp', 0.0),
                    "Latency": lat, "Retry_Rate": retry, "RSSI": rssi,
                    "Norm_DL_Tput": ap_feats[4], "Norm_UL_Tput": ap_feats[5], "Norm_RSSI": ap_feats[6],
                    "Norm_Retry": ap_feats[7], "Norm_Latency": ap_feats[8], "Rel_Tput": ap_feats[9],
                    "Rel_Retry": ap_feats[10], "Rel_Latency": ap_feats[11],
                    "SLO_Type": slo_type_log, "SLO_Violated": slo_violated_log,
                    "Guardrail_Enforced": guardrail_active, 
                    "Guardrail_Action": guardrail_action if guardrail_action != "None" and guardrail_action != "N/A" else ap_violation_text,
                    "Config_Churn": churn_count, "Action_Explanation": step_reasons.get(f"AP_{i+1}", "N/A")
                })
            
            self.logger.log_step_metrics(rows_to_log)
            self.kpi_tracker.record_step(step, real_metrics["tput"], real_metrics["retry"], real_metrics["latency"], step_reward, profile)
            
            obs = next_obs
            self.prev_raw_action = safe_raw_action

        self.kpi_tracker.print_summary()
        wandb.finish()

if __name__ == "__main__":
    # --- PLEASE UPDATE THESE PATHS TO YOUR LOCAL NETSIM INSTALLATION ---
    CONFIG_PATH  #= PATH TO WORKSPACE
    APP_PATH    #= #PATH TO NETSIM APP
    IO_PATH      #= #PATH TO NETSIM EXPERIMENT
    LICENSE_PATH  #= PATH TO LICENSE 
    
    CHECKPOINT  = "checkpoint_14999.pt"`

    if not os.path.exists(CONFIG_PATH):
        print(f"\n[FATAL] Configuration file not found at: {CONFIG_PATH}")
        print("Please update CONFIG_PATH to match your local NetSim setup.")
        exit(1)

    orchestrator = RealTimeOrchestrator(
        CONFIG_PATH, APP_PATH, IO_PATH, LICENSE_PATH, 
        checkpoint_path=CHECKPOINT, 
        use_gnn=False,
        use_guardrails=True 
    )
    
    orchestrator.run_loop(steps=100000, profile="DEFAULT")