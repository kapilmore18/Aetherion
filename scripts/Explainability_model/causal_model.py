import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.multioutput import MultiOutputRegressor

class CausalOutcomePredictor:
    def __init__(self, feature_names):
        self.feature_names = feature_names
        # Predicts the ENTIRE next state vector based on State + Action
        self.model = MultiOutputRegressor(
            RandomForestRegressor(n_estimators=50, max_depth=10, n_jobs=-1)
        )
        self.is_fitted = False

    def train(self, states, actions, next_states):
        """
        Trains the forward dynamics model (Physics of the network).
        Input: Concat(State_t, Action_t)
        Target: State_t+1
        """
        print(f"Training Causal Predictor on {len(states)} transitions...")
        X = np.hstack([states, actions])
        Y = next_states
        self.model.fit(X, Y)
        self.is_fitted = True

    def predict_uplift(self, current_state, action, driver_feature_idx):
        """
        Calculates the statistical % change for the specific driver feature.
        """
        if not self.is_fitted:
            return "prediction pending"

        # 1. Predict Future State
        input_vec = np.hstack([current_state, action]).reshape(1, -1)
        predicted_next_state = self.model.predict(input_vec)[0]

        # 2. Extract Values
        current_val = current_state[driver_feature_idx]
        future_val = predicted_next_state[driver_feature_idx]

        # 3. Calculate % Delta
        if current_val == 0:
            pct_change = 0.0
        else:
            pct_change = ((future_val - current_val) / current_val) * 100

        # 4. Format Output String
        # Heuristic: Determine directionality for display
        sign = "+" if pct_change > 0 else ""
        
        # Clean up the name for display
        raw_name = self.feature_names[driver_feature_idx % len(self.feature_names)]
        display_name = raw_name.replace("_norm", "").replace("_", " ").title()
        
        # Special handling for common metrics
        if "Retry" in display_name: display_name = "P95 Retries"
        if "Lat" in display_name: display_name = "Latency"
        
        return f"predicted {display_name} {sign}{pct_change:.1f}%"