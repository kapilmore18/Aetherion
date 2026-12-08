import numpy as np
import shap
from sklearn.ensemble import RandomForestRegressor

class MultiAPExplainer:
    def __init__(self, num_aps, feature_names, features_per_ap=12, gnn_dim=8):
        self.num_aps = num_aps
        self.feature_names = feature_names
        self.features_per_ap = features_per_ap
        self.gnn_dim = gnn_dim
        self.state_per_ap = features_per_ap + gnn_dim
        
        # A lightweight model to mimic the RL Agent's policy
        self.model = RandomForestRegressor(n_estimators=50, max_depth=12, n_jobs=-1)
        self.explainer = None
        self.is_fitted = False

        # Maps technical variable names to Source 100 style reasons
        self.reason_map = {
            "retry_norm": "High Retries/Interference",
            "lat_norm": "Latency Spike",
            "dl_norm": "Low Downlink Throughput",
            "ul_norm": "Uplink Saturation",
            "rssi_norm": "Weak Signal Coverage",
            "rel_tp": "Throughput Imbalance",
            "gnn": "High Neighbor Coupling (GNN)"
        }

    def train(self, states, actions):
        """
        Trains the surrogate model to mimic the RL agent.
        states: (N, Total_Features)
        actions: (N, Total_Actions)
        """
        print(f"Training Explainer on {len(states)} samples...")
        self.model.fit(states, actions)
        
        # optimized SHAP for Trees (Instant)
        # We use a background summary to keep inference fast
        self.explainer = shap.TreeExplainer(self.model)
        self.is_fitted = True

    def get_driver_feature(self, ap_idx, state_vector):
        """
        Identifies the single feature that contributed most to the decision.
        Returns: (feature_index_global, feature_name, condition_string)
        """
        # 1. Calculate SHAP values for this specific state
        # shap_values shape: (Num_Outputs, Num_Features)
        shap_values = self.explainer.shap_values(state_vector.reshape(1, -1))
        
        # Aggregate SHAP values across all action dimensions (magnitude)
        # We want to know which input feature pushed the *overall* configuration
        if isinstance(shap_values, list):
            avg_shap = np.sum([np.abs(s) for s in shap_values], axis=0).flatten()
        else:
            avg_shap = np.abs(shap_values).flatten()

        # 2. Slice for this specific AP
        start_idx = ap_idx * self.state_per_ap
        end_idx = start_idx + self.state_per_ap
        
        ap_shap = avg_shap[start_idx:end_idx]
        local_max_idx = np.argmax(ap_shap)
        global_idx = start_idx + local_max_idx
        
        # 3. Get Feature Details
        # Check if it's a GNN feature (usually at the end of the slice)
        if local_max_idx >= self.features_per_ap:
            feat_name = "gnn"
            val = state_vector[global_idx] # The embedding value
        else:
            feat_name = self.feature_names[local_max_idx]
            val = state_vector[global_idx]

        # 4. Format Condition String
        base_reason = self.reason_map.get(feat_name, f"Optimization ({feat_name})")
        
        if feat_name == "gnn":
            condition = f"{base_reason} (coupling={val:.2f})"
        else:
            # e.g., "85% High Retries/Interference"
            percentage = int(val * 100)
            condition = f"{percentage}% {base_reason}"

        return global_idx, feat_name, condition