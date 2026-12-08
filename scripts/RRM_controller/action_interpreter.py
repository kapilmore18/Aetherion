import numpy as np

class ActionInterpreter:
    def __init__(self):
        # Mappings matching your environment logic
        self.VALID_CHANNELS = {
            "2.4_20": [
                "1_2412", "2_2417", "3_2422", "4_2427", "5_2432", 
                "6_2437", "7_2442", "8_2447", "9_2452", "10_2457", "11_2462", "12_2467", "13_2472"
            ],
            "2.4_40": ["3_2422", "11_2462"],
            "5_20": [
                "36_5180", "40_5200", "44_5220", "48_5240", "52_5260", "56_5280", "60_5300", "64_5320",
                "100_5500", "104_5520", "108_5540", "112_5560", "116_5580", "120_5600", "124_5620", "128_5640",
                "132_5660", "136_5680", "140_5700", "144_5720", "149_5745", "153_5765", "157_5785", "161_5805", "165_5825"
            ],
            "5_40": ["38_5190", "46_5230", "54_5270", "62_5310", "102_5510", "110_5510", "118_5590", "126_5630", "134_5670", "142_5710", "151_5755", "159_5795"],
            "5_80": ["42_5210", "58_5290", "106_5530", "122_5610", "138_5690", "155_5775"],
            "5_160": ["50_5250", "114_5570"]
        }
        self.VALID_WIDTHS = {"2.4": ["20", "40"], "5": ["20", "40", "80", "160"]}

    def decode_action(self, raw_action_vector, current_ap_states, num_aps):
        """
        Converts raw RL actions (-1 to 1) into physical network settings.
        """
        decoded_actions = []
        
        for i in range(num_aps):
            base = i * 4
            
            # Extract Raw Actions (-1.0 to 1.0)
            act_pwr = float(raw_action_vector[base])
            act_band = float(raw_action_vector[base + 1])
            act_width = float(raw_action_vector[base + 2])
            act_ch = float(raw_action_vector[base + 3])
            
            # Get Current State (Needed for Power Delta)
            current_pwr = current_ap_states[i]['pwr'] if i < len(current_ap_states) else 20
            
            # A. Power (Delta logic)
            pwr_change = act_pwr * 10.0
            new_pwr = int(np.clip(round(current_pwr + pwr_change), 1, 100))
            
            # B. Band
            new_band = "2.4" if act_band < 0.0 else "5"
            
            # C. Width
            candidates_w = self.VALID_WIDTHS[new_band]
            w_norm = (act_width + 1.0) / 2.0
            w_idx = int(np.floor(w_norm * len(candidates_w)))
            w_idx = max(0, min(w_idx, len(candidates_w) - 1))
            new_width = candidates_w[w_idx]
            
            # D. Channel
            key = f"{new_band}_{new_width}"
            candidates_c = self.VALID_CHANNELS.get(key, [])
            if not candidates_c:
                candidates_c = self.VALID_CHANNELS.get("5_20", ["36_5180"])
            
            c_norm = (act_ch + 1.0) / 2.0
            c_idx = int(np.floor(c_norm * len(candidates_c)))
            c_idx = max(0, min(c_idx, len(candidates_c) - 1))
            new_ch_str = candidates_c[c_idx]
            
            try: new_ch_num = int(new_ch_str.split('_')[0])
            except: new_ch_num = 0
            
            decoded_actions.append({
                "ap_index": i,
                "power": new_pwr,
                "band": new_band,
                "width": new_width,
                "channel": new_ch_num,
                "channel_str": new_ch_str
            })
            
        return decoded_actions

    def encode_action(self, physical_actions, current_ap_states):
        """
        Converts sanitized physical actions back to a raw action vector (-1 to 1).
        Required for passing the guarded actions back to the NetSim Environment.
        """
        num_aps = len(physical_actions)
        raw_vector = np.zeros(num_aps * 4, dtype=np.float32)
        
        for i, act in enumerate(physical_actions):
            base = i * 4
            curr_pwr = current_ap_states[i]['pwr']
            
            # 1. Reverse Power (Calculate Delta)
            # pwr_change = new - old
            # act_pwr = pwr_change / 10.0
            diff = act['power'] - curr_pwr
            raw_pwr = np.clip(diff / 10.0, -1.0, 1.0)
            
            # 2. Reverse Band
            raw_band = -1.0 if act['band'] == "2.4" else 1.0
            
            # 3. Reverse Width
            candidates_w = self.VALID_WIDTHS[act['band']]
            if act['width'] in candidates_w:
                idx = candidates_w.index(act['width'])
                # w_norm = idx / len
                # w_norm = (raw + 1) / 2  =>  raw = 2*w_norm - 1
                # To be safe, we target the middle of the bin
                w_norm = (idx + 0.5) / len(candidates_w)
                raw_width = 2.0 * w_norm - 1.0
            else:
                raw_width = 0.0
                
            # 4. Reverse Channel
            key = f"{act['band']}_{act['width']}"
            candidates_c = self.VALID_CHANNELS.get(key, [])
            # Try to match by string first, then number
            idx = -1
            if act['channel_str'] in candidates_c:
                idx = candidates_c.index(act['channel_str'])
            else:
                # Fallback: find by number
                for k, c_str in enumerate(candidates_c):
                    if str(act['channel']) in c_str:
                        idx = k
                        break
            
            if idx != -1:
                c_norm = (idx + 0.5) / len(candidates_c)
                raw_ch = 2.0 * c_norm - 1.0
            else:
                raw_ch = 0.0
                
            raw_vector[base] = raw_pwr
            raw_vector[base+1] = raw_band
            raw_vector[base+2] = raw_width
            raw_vector[base+3] = raw_ch
            
        return raw_vector