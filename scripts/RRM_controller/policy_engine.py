import numpy as np
import random
import copy

class PolicyGuardrails:
    """
    Implements Safety/Service Level Objective (SLO) checks.
    
    CRITICAL UPDATES for STABILITY:
    1. Sequential Logic: Updates 'live' state during the loop to prevent APs colliding in the same step.
    2. Modulo Steering: Distributes 2.4GHz APs to [1, 6, 11] based on ID to prevent clumping.
    3. DFS Randomization: Prevents 'Parking Lot' congestion on Ch 36.
    4. Emergency Dampening: Forces 3-step wait to allow client reconnection.
    5. State Sync: Allows Orchestrator to reset internal state after a rollback.
    """
    def __init__(self):
        # --- STATE TRACKING ---
        self.last_change_time = {} 
        self.previous_states = {}

        # --- SAFE CHANNEL LISTS (DFS Fallbacks) ---
        self.SAFE_NON_DFS_CHANNELS = [
            "36_5180", "40_5200", "44_5220", "48_5240",  # UNII-1
            "149_5745", "153_5765", "157_5785", "161_5805", "165_5825" # UNII-3
        ]

        # --- PROFILES ---
        self.CATALOGS = {
            "DEFAULT": {
                "max_tx_power": 60,       # Capped to prevent "Screaming AP"
                "min_tx_power": 5,        
                "dfs_allowed": False,      
                "latency_limit_us": 20000, 
                "min_width": "20",
                "min_throughput_mbps": 1.0,
                "max_retry_rate": 0.1,   
                "desc": "Standard (Tput > 1Mbps, Retry < 10%)",
                "change_cooldown_steps": 10, 
                "blast_radius_max_changes": 1
            },
            "VOICE_CRITICAL": {
                "max_tx_power": 50, "min_tx_power": 10, "dfs_allowed": False,     
                "latency_limit_us": 15000, "min_width": "20", "min_throughput_mbps": 0.5,
                "max_retry_rate": 0.01, "desc": "Voice Opt",
                "change_cooldown_steps": 10, "blast_radius_max_changes": 2
            },
            "HIGH_THROUGHPUT": {
                "max_tx_power": 80, "min_tx_power": 20, "dfs_allowed": True,
                "latency_limit_us": 50000, "min_width": "40", "min_throughput_mbps": 10.0,
                "max_retry_rate": 0.05, "desc": "High Tput",
                "change_cooldown_steps": 5, "blast_radius_max_changes": 2
            }
        }
        
        # --- VALID CHANNEL MAP ---
        self.VALID_CHANNELS = {
            "2.4_20": ["1_2412", "2_2417", "3_2422", "4_2427", "5_2432", "6_2437", "7_2442", "8_2447", "9_2452", "10_2457", "11_2462", "12_2467", "13_2472"],
            "2.4_40": ["3_2422", "11_2462"],
            "5_20": ["36_5180", "40_5200", "44_5220", "48_5240", "52_5260", "56_5280", "60_5300", "64_5320", "100_5500", "104_5520", "108_5540", "112_5560", "116_5580", "120_5600", "124_5620", "128_5640", "132_5660", "136_5680", "140_5700", "144_5720", "149_5745", "153_5765", "157_5785", "161_5805", "165_5825"],
            "5_40": ["38_5190", "46_5230", "54_5270", "62_5310", "102_5510", "110_5510", "118_5590", "126_5630", "134_5670", "142_5710", "151_5755", "159_5795"],
            "5_80": ["42_5210", "58_5290", "106_5530", "122_5610", "138_5690", "155_5775"],
            "5_160": ["50_5250", "114_5570"]
        }
        self.DFS_CHANNELS = [52, 56, 60, 64, 100, 104, 108, 112, 116, 120, 124, 128, 132, 136, 140, 144]

        # Split width values by band for dynamic calculation
        self.WIDTH_VALUES = {
            "2.4": {"20": 20, "40": 40},
            "5": {"20": 20, "40": 40, "80": 80, "160": 160}
        }

    def sync_states(self, external_states, current_step):
        """
        CRITICAL FIX: Called by Orchestrator after a Rollback.
        Resets internal memory to match the reverted network state.
        
        FIXED: Normalize keys to the standard Policy Engine/ActionInterpreter format.
        """
        clean_states = copy.deepcopy(external_states)
        for ap_id, state in clean_states.items():
            
            # --- Power Normalization ---
            if 'pwr' in state and 'power' not in state:
                state['power'] = state['pwr']
            elif 'pwr' not in state and 'power' in state:
                state['pwr'] = state['power'] # Ensure both exist for compatibility

            # --- Channel Normalization ---
            if 'ch_str' in state and 'channel_str' not in state:
                state['channel_str'] = state['ch_str']
            elif 'ch_str' not in state and 'channel_str' in state:
                state['ch_str'] = state['channel_str'] # Ensure both exist for compatibility
                
            if 'ch_num' in state and 'channel' not in state:
                state['channel'] = state['ch_num']
            elif 'ch_num' not in state and 'channel' in state:
                state['ch_num'] = state['channel'] # Ensure both exist for compatibility
                
        self.previous_states = clean_states
        # Reset last change time to now
        for ap_id in self.previous_states:
            self.last_change_time[ap_id] = current_step

    def _get_valid_channel(self, band, width, current_ch_num):
        key = f"{band}_{width}"
        candidates = self.VALID_CHANNELS.get(key, self.VALID_CHANNELS["5_20"])
        for ch_str in candidates:
            if str(current_ch_num) in ch_str:
                return int(ch_str.split('_')[0]), ch_str
        new_str = random.choice(candidates)
        return int(new_str.split('_')[0]), new_str

    def _get_central_freq(self, ch_str):
        if not ch_str or "_" not in str(ch_str): return 0
        try: return int(str(ch_str).split('_')[1])
        except: return 0

    def check_slo_compliance(self, profile_name, tput_mbps, latency_us, retry_rate):
        rules = self.CATALOGS.get(profile_name, self.CATALOGS["DEFAULT"])
        violated = False
        if tput_mbps < rules["min_throughput_mbps"]: violated = True
        if latency_us > rules["latency_limit_us"]: violated = True
        if retry_rate > rules["max_retry_rate"]: violated = True
        return rules["desc"], violated

    def apply_guardrails(self, physical_actions, current_state_vector, current_step_count, active_profile="DEFAULT"):
        rules = self.CATALOGS.get(active_profile, self.CATALOGS["DEFAULT"])
        safe_actions = []
        violations = []
        
        STATE_FEATS_PER_AP = 12
        MAX_LATENCY_US = 20000.0 
        changes_in_this_step = 0
        
        # --- SEQUENTIAL TRACKING ---
        current_step_positions = self.previous_states.copy()

        for i, act in enumerate(physical_actions):
            safe_act = act.copy()
            
            # Normalize incoming action power key
            if 'pwr' in safe_act and 'power' not in safe_act:
                safe_act['power'] = safe_act['pwr']
            
            ap_id = f"AP_{i}" 
            prev_state = self.previous_states.get(ap_id, {})
            
            # --- PHASE A: DETECT EMERGENCY ---
            is_emergency = False
            if current_state_vector is not None:
                idx_retry = i * STATE_FEATS_PER_AP + 7
                idx_lat = i * STATE_FEATS_PER_AP + 8
                if idx_retry < len(current_state_vector):
                    retry_val = current_state_vector[idx_retry]
                    lat_norm = current_state_vector[idx_lat]
                    if retry_val > rules["max_retry_rate"]: is_emergency = True
                    if (lat_norm * MAX_LATENCY_US) > rules["latency_limit_us"]: is_emergency = True

            # --- PHASE B: STATIC SAFETY ---
            modifications_made = False

            # 1. Power Cap
            if 'power' in safe_act:
                if safe_act['power'] > rules["max_tx_power"]:
                    safe_act['power'] = rules["max_tx_power"]
                elif safe_act['power'] < rules["min_tx_power"]:
                    safe_act['power'] = rules["min_tx_power"]

            # 2. DFS Randomization (The "Parking Lot" Fix)
            is_5ghz = safe_act['band'] == "5"
            try: ch_num = int(safe_act['channel'])
            except: ch_num = 0
            is_dfs = ch_num in self.DFS_CHANNELS
            
            if not rules["dfs_allowed"] and is_5ghz and is_dfs:
                new_safe_str = random.choice(self.SAFE_NON_DFS_CHANNELS)
                new_safe_num = int(new_safe_str.split('_')[0])
                safe_act['channel'] = new_safe_num
                safe_act['channel_str'] = new_safe_str
                modifications_made = True
                violations.append(f"{ap_id}: DFS blocked. Moved to Safe Ch {new_safe_num}.")

            # 3. Width Tightening
            if is_emergency and safe_act['width'] != "20":
                safe_act['width'] = "20"
                modifications_made = True
                violations.append(f"{ap_id}: High Error Rate. Width dropped to 20MHz.")

            if modifications_made and not is_dfs:
                # Re-calculate channel if width/DFS state changed
                new_num, new_str = self._get_valid_channel(safe_act['band'], safe_act['width'], safe_act['channel'])
                safe_act['channel'] = new_num
                safe_act['channel_str'] = new_str

            # --- PHASE C: COOLDOWN & STABILITY ---
            is_changed = False
            if prev_state:
                # Use .get() for ALL state comparisons to prevent KeyError
                p_curr = safe_act.get('power', 20)
                # Use 'power' as the primary key for state comparison
                p_prev = prev_state.get('power', 20) 

                c_curr = safe_act.get('channel')
                # Use 'channel' as the primary key for state comparison
                c_prev = prev_state.get('channel', 0) 
                
                w_curr = safe_act.get('width')
                w_prev = prev_state.get('width')
                
                if (p_curr != p_prev or 
                    c_curr != c_prev or 
                    w_curr != w_prev):
                    is_changed = True
                
                # Hysteresis
                if abs(p_curr - p_prev) < 5 and not modifications_made:
                     safe_act['power'] = p_prev
                     if c_curr == c_prev and w_curr == w_prev:
                         is_changed = False
            else:
                is_changed = True # First step

            last_change_step = self.last_change_time.get(ap_id)
            if is_changed and last_change_step is not None:
                steps_since = current_step_count - last_change_step
                min_wait = 3 if is_emergency else rules["change_cooldown_steps"]
                if steps_since < min_wait:
                    if prev_state:
                        # CRITICAL FIX 1: Ensure all ActionInterpreter keys are present when blocking and reverting
                        reverted_config = prev_state.copy()
                        
                        # Synchronize channel keys (ch_str/ch_num are from rollback state)
                        if 'ch_str' in reverted_config and 'channel_str' not in reverted_config:
                             reverted_config['channel_str'] = reverted_config['ch_str']
                        if 'ch_num' in reverted_config and 'channel' not in reverted_config:
                             reverted_config['channel'] = reverted_config['ch_num']
                        if 'pwr' in reverted_config and 'power' not in reverted_config:
                             reverted_config['power'] = reverted_config['pwr']
                             
                        safe_act = reverted_config.copy()
                        is_changed = False
                        msg = "EMERGENCY" if is_emergency else "Standard"
                        violations.append(f"{ap_id}: {msg} Cooldown active ({steps_since}/{min_wait}). Change blocked.")

            # --- PHASE D: DYNAMIC INTERFERENCE (Sequential & Modulo) ---
            if is_changed and safe_act['band'] == "2.4":
                my_freq = self._get_central_freq(safe_act.get('channel_str', ''))
                try: my_width = int(safe_act.get('width', '20'))
                except: my_width = 20
                
                has_collision = False
                for other_id, other_state in current_step_positions.items():
                    if other_id == ap_id: continue 
                    if other_state.get('band') != "2.4": continue 
                    
                    other_freq = self._get_central_freq(other_state.get('channel_str', ''))
                    try: other_width = int(other_state.get('width', '20'))
                    except: other_width = 20
                    
                    # Compute Physics-based Separation
                    required_sep = (my_width + other_width) / 2 + 5
                    if abs(my_freq - other_freq) < required_sep:
                        has_collision = True
                        break
                
                if has_collision:
                    # MODULO STEERING
                    target_channels = [1, 6, 11]
                    # Use AP index i for deterministic steering
                    best = target_channels[i % 3] 
                    
                    safe_act['channel'] = best
                    if best == 1: safe_act['channel_str'] = "1_2412"
                    elif best == 6: safe_act['channel_str'] = "6_2437"
                    elif best == 11: safe_act['channel_str'] = "11_2462"
                    
                    violations.append(f"{ap_id}: Interference detected. Modulo steered to Ch {best}.")

            # --- PHASE E: BLAST RADIUS ---
            if is_changed:
                if changes_in_this_step >= rules["blast_radius_max_changes"]:
                    if prev_state:
                        # CRITICAL FIX 1: Ensure all ActionInterpreter keys are present when blocking and reverting
                        reverted_config = prev_state.copy()
                        
                        # Synchronize channel keys (ch_str/ch_num are from rollback state)
                        if 'ch_str' in reverted_config and 'channel_str' not in reverted_config:
                             reverted_config['channel_str'] = reverted_config['ch_str']
                        if 'ch_num' in reverted_config and 'channel' not in reverted_config:
                             reverted_config['channel'] = reverted_config['ch_num']
                        if 'pwr' in reverted_config and 'power' not in reverted_config:
                             reverted_config['power'] = reverted_config['pwr']
                             
                        safe_act = reverted_config.copy()
                        is_changed = False
                        violations.append(f"{ap_id}: Blast Radius limit reached. Change queued.")
                else:
                    changes_in_this_step += 1

            # --- PHASE F: UPDATE HISTORY & LIVE MAP ---
            if prev_state:
                p_curr = safe_act.get('power', 20)
                p_prev = prev_state.get('power', 20)
                
                final_changed = (p_curr != p_prev or 
                                 safe_act.get('channel') != prev_state.get('channel') or
                                 safe_act.get('width') != prev_state.get('width'))
                if final_changed:
                    self.last_change_time[ap_id] = current_step_count
            else:
                self.last_change_time[ap_id] = current_step_count
            
            # Update history (normalize for future cooldown checks/rollbacks)
            history_state = safe_act.copy()
            # Policy Engine stores its own state with simple keys
            if 'channel_str' in history_state and 'ch_str' not in history_state:
                history_state['ch_str'] = history_state['channel_str']
            if 'channel' in history_state and 'ch_num' not in history_state:
                history_state['ch_num'] = history_state['channel']
            if 'power' in history_state and 'pwr' not in history_state:
                history_state['pwr'] = history_state['power']
                
            self.previous_states[ap_id] = history_state
            # Update LIVE map for next AP in this loop
            current_step_positions[ap_id] = history_state
            
            safe_actions.append(safe_act)

        return safe_actions, violations