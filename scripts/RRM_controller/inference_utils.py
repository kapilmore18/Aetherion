import numpy as np

def generate_arista_reason_code(ap_idx, state, action, prev_action, explainer, predictor):
    """
    Generates the final formatted string for a single AP.
    Format: [Condition]; [Action]; [Predicted Outcome]
    """
    if prev_action is None:
        return "Initializing..."

    # 1. Action Parser (The "What")
    # Identify what changed for this AP
    # Assumptions: Action vector structure is [Power, Band, Width, Channel] per AP
    ACTIONS_PER_AP = 4
    start_a = ap_idx * ACTIONS_PER_AP
    ap_act_curr = action[start_a : start_a+ACTIONS_PER_AP]
    ap_act_prev = prev_action[start_a : start_a+ACTIONS_PER_AP]
    
    # Check for changes
    diff = ap_act_curr - ap_act_prev
    if np.allclose(diff, 0, atol=0.01):
        return None # No change, no reason needed

    # Describe the dominant change
    change_idx = np.argmax(np.abs(diff))
    act_names = ["Tx Power", "Band", "Channel Width", "Channel"]
    
    if change_idx == 3: # Channel
        action_str = "Channel Switched (DFS/Noise)"
    else:
        direction = "increased" if diff[change_idx] > 0 else "reduced"
        action_str = f"{act_names[change_idx]} {direction}"

    # 2. Explainer (The "Why")
    driver_global_idx, driver_name, condition_str = explainer.get_driver_feature(ap_idx, state)

    # 3. Predictor (The "Outcome")
    outcome_str = predictor.predict_uplift(state, action, driver_global_idx)

    # 4. Combine
    return f"{condition_str}; {action_str}; {outcome_str}"