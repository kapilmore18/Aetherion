from __future__ import annotations
import pandas as pd
import xml.etree.ElementTree as ET
import os
import math
from .helpers import is_client, is_ap

# --- CONFIGURATION ---
GRID_CELL_SIZE = 150.0  # Size of each grid square in meters
CANVAS_WIDTH = 500.0   # Width of the simulation area (used to calculate row/col)

OUTPUT_DIR = "preprocessing_outputs"

def parse_netsim_xml(xml_path: str) -> dict:
    """
    Parses Configuration.xml to extract X, Y coordinates for devices.
    Returns: { 'Device_Name': (x, y) }
    """
    if not os.path.exists(xml_path):
        print(f"[ERROR] XML Configuration not found at: {xml_path}")
        return {}

    coords = {}
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        # NetSim XML structure: Find all 'DEVICE' tags recursively
        for device in root.iter('DEVICE'):
            name = device.get('DEVICE_NAME')
            pos = device.find('POS_3D')
            
            if pos is not None and name:
                try:
                    x = float(pos.get('X_OR_LON'))
                    y = float(pos.get('Y_OR_LAT'))
                    coords[name] = (x, y)
                except (ValueError, TypeError):
                    continue
                    
    except ET.ParseError as e:
        print(f"[ERROR] Failed to parse XML: {e}")
        return {}

    return coords

def get_fixed_region(x: float, y: float) -> int:
    """
    Calculates the Region ID based on a Fixed Grid.
    Region ID = (Row * Num_Cols) + Col
    """
    col = int(x // GRID_CELL_SIZE)
    row = int(y // GRID_CELL_SIZE)
    
    if GRID_CELL_SIZE <= 0:
        return 0
        
    num_cols_per_row = int(CANVAS_WIDTH // GRID_CELL_SIZE)
    region_id = (row * num_cols_per_row) + col
    return region_id

def get_client_ap_map(radio_log_path: str) -> dict:
    """
    Reads the Radio Log to find which AP each Client is associated with.
    """
    if not os.path.exists(radio_log_path):
        return {}
    
    mapping = {}
    try:
        df = pd.read_csv(radio_log_path)
        # Filter for Downlink only (AP -> Client)
        df = df[df['Transmitter Name'].apply(is_ap) & df['Receiver Name'].apply(is_client)]
        
        if df.empty:
            return {}

        for client, group in df.groupby('Receiver Name'):
            if not group.empty:
                top_ap = group['Transmitter Name'].mode()[0]
                mapping[client] = top_ap
            
    except Exception:
        pass
        
    return mapping

def save_location_metrics(xml_path: str, radio_log_path: str):
    """
    Main function to generate location CSV.
    Now supports both CLIENTS and APs.
    """
    print(f"[INFO] Parsing XML from: {xml_path}")
    
    # 1. Get Coordinates
    device_coords = parse_netsim_xml(xml_path)
    if not device_coords:
        print("[WARN] No device coordinates found.")
        return

    # 2. Get Associations (only needed for clients)
    client_ap_map = get_client_ap_map(radio_log_path)
    
    results = []
    
    for device, (x, y) in device_coords.items():
        
        # Calculate Region for everyone (Client or AP)
        region_num = get_fixed_region(x, y)
        val_str = f"({x:.2f}, {y:.2f}, {region_num})"

        # CASE 1: It is a Client
        if is_client(device):
            associated_ap = client_ap_map.get(device, "N/A")
            results.append({
                "Metric": "802.11mc_location",
                "AP": associated_ap,
                "Client": device,
                "Value": region_num
            })

        # CASE 2: It is an AP (New Logic)
        elif is_ap(device):
            results.append({
                "Metric": "ap_location", # Distinct metric name for easy filtering
                "AP": device,            # The AP is itself
                "Client": "N/A",         # No client involved for infrastructure location
                "Value": val_str
            })

    # 3. Save to CSV
    if not results:
        print(f"[WARN] No valid devices found in XML.")
        return

    df = pd.DataFrame(results)
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, "metric_location.csv")
    df.to_csv(out_path, index=False)
    print(f"[INFO] Saved: {out_path}")

# def generate_neighbour_report(device_coords: dict, threshold: float = 50.0) -> list:
#     """
#     Generates Neighbor Reports for APs.
#     Rule: 
#     1. Include neighbors within 'threshold' meters.
#     2. If no neighbors found within threshold, include the single Nearest AP.
#     """
#     # Filter dictionary to only include APs
#     aps = {name: pos for name, pos in device_coords.items() if is_ap(name)}
    
#     report_rows = []
    
#     for src_name, (x1, y1) in aps.items():
#         neighbors = []
#         nearest_ap = None
#         min_dist = float('inf')
        
#         # Compare against every other AP
#         for dst_name, (x2, y2) in aps.items():
#             if src_name == dst_name:
#                 continue 
            
#             # Calculate Euclidean Distance
#             dist = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
            
#             # Track Nearest AP (for fallback)
#             if dist < min_dist:
#                 min_dist = dist
#                 nearest_ap = dst_name
            
#             # Standard Threshold Check
#             if dist <= threshold:
#                 neighbors.append(dst_name)
        
#         # --- FALLBACK LOGIC ---
#         # If list is empty but we found at least one other AP in the network
#         if not neighbors and nearest_ap is not None:
#             neighbors.append(nearest_ap)
            
#         # Format as tuple string: e.g., "('Branch_2_AP_1', 'Branch_2_AP_3')"
#         val_str = str(tuple(neighbors))
        
#         report_rows.append({
#             "Metric": "neighbor_report",
#             "AP": src_name,
#             "Client": "nil",
#             "Value": val_str
#         })
        
#     return report_rows
def generate_neighbour_report(device_coords: dict, threshold: float = 50.0) -> list:
    """
    Generates Neighbor Reports for APs.
    Logic:
    1. Calculate distances to ALL other APs.
    2. Sort them by distance (Ranking: Closest = Rank 1).
    3. Filter to keep only those within 'threshold' meters.
    4. Fallback: If no neighbors within threshold, keep the single nearest AP (Rank 1).
    """
    # Filter dictionary to only include APs
    aps = {name: pos for name, pos in device_coords.items() if is_ap(name)}
    
    report_rows = []
    
    for src_name, (x1, y1) in aps.items():
        # List to store tuples of (distance, ap_name)
        candidates = []
        
        # 1. Calculate distances to all other APs
        for dst_name, (x2, y2) in aps.items():
            if src_name == dst_name:
                continue 
            
            dist = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
            candidates.append((dist, dst_name))
            
        # 2. Sort candidates by distance (Ascending Order -> Ranking)
        # The closest AP will be at index 0
        candidates.sort(key=lambda x: x[0])
        
        # 3. Filter: Create list of names strictly within threshold
        neighbors = [name for dist, name in candidates if dist <= threshold]
        
        # 4. Fallback: If list is empty, force include the nearest one (Rank 1)
        if not neighbors and candidates:
            neighbors.append(candidates[0][1])
            
        # 5. Format as tuple string
        # The order in this tuple now represents the RANK (Distance)
        val_str = str(tuple(neighbors))
        
        report_rows.append({
            "Metric": "neighbor_report",
            "AP": src_name,
            "Client": "nil",
            "Value": val_str
        })
        
    return report_rows
def save_neighbor_report(xml_path: str):
    """
    Parses the XML, generates the neighbor report, and saves it 
    to a NEW CSV file named 'metric_neighbor_report.csv'.
    """
    print(f"[INFO] Generating Neighbor Report from: {xml_path}")
    
    # 1. Get Coordinates
    device_coords = parse_netsim_xml(xml_path)
    if not device_coords:
        print("[WARN] No device coordinates found.")
        return

    # 2. Generate the Report Data using the logic defined earlier
    # (Calls the function we added previously)
    neighbor_data = generate_neighbour_report(device_coords)

    if not neighbor_data:
        print(f"[WARN] No APs found to generate report.")
        return

    # 3. Save to a SEPARATE CSV file
    df = pd.DataFrame(neighbor_data)
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, "metric_neighbor_ranking.csv")
    
    df.to_csv(out_path, index=False)
    print(f"[INFO] Saved Neighbor Report: {out_path}")

# --- PHYSICS CONSTANTS ---
DEFAULT_TX_POWER_DBM = 20.0  # 100 mW
DEFAULT_PATH_LOSS_EXP = 3.5  # Standard Indoor
FREQ_2_4_GHZ = 2.412e9
FREQ_5_GHZ = 5.180e9
SPEED_OF_LIGHT = 3e8

def get_physics_params(xml_path: str) -> dict:
    """
    Parses Configuration.xml to find Physics Model parameters.
    """
    params = {
        "TX_POWER_DBM": DEFAULT_TX_POWER_DBM,
        "PATH_LOSS_EXP": DEFAULT_PATH_LOSS_EXP,
        "REF_LOSS_DB": 40.0 # Default for 2.4GHz
    }
    
    if not os.path.exists(xml_path):
        return params

    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        # 1. Get Path Loss Exponent
        for path_loss in root.iter('PATH_LOSS'):
            exp = path_loss.get('PATH_LOSS_EXPONENT')
            if exp:
                params["PATH_LOSS_EXP"] = float(exp)
                break 

        # 2. Get Tx Power (Convert mW to dBm)
        for prop in root.iter('PROTOCOL_PROPERTY'):
            pwr = prop.get('TX_POWER')
            if pwr:
                pwr_mw = float(pwr)
                if pwr_mw > 0:
                    params["TX_POWER_DBM"] = 10 * math.log10(pwr_mw)
                break

        # 3. Calculate Reference Loss (Frequency Check)
        freq_hz = FREQ_2_4_GHZ 
        for phy in root.iter('PHYSICAL_LAYER'):
            std = phy.get('STANDARD')
            if std:
                if "11ac" in std or "11ax" in std or "5" in str(phy.get('FREQUENCY_BAND', '')):
                    freq_hz = FREQ_5_GHZ
                break
        
        # Free Space Path Loss at 1 meter (d0)
        params["REF_LOSS_DB"] = 20 * math.log10((4 * math.pi * 1.0 * freq_hz) / SPEED_OF_LIGHT)

    except Exception as e:
        print(f"[WARN] Physics parsing error: {e}")

    return params

def calculate_theoretical_rssi(distance: float, params: dict) -> float:
    """ Calculates RSSI using Log-Distance Path Loss Model """
    if distance <= 1.0: 
        return params["TX_POWER_DBM"] - params["REF_LOSS_DB"]
    
    path_loss = params["REF_LOSS_DB"] + (10.0 * params["PATH_LOSS_EXP"] * math.log10(distance))
    return round(params["TX_POWER_DBM"] - path_loss, 2)

def calculate_rcpi(rssi: float) -> int:
    """ Converts RSSI to 802.11k RCPI (0-220) """
    if rssi <= -110.0: return 0
    if rssi >= 0.0: return 220
    return int(2 * (rssi + 110))

def generate_beacon_report_data(device_coords: dict, xml_path: str) -> list:
    """
    Generates virtual beacon report data using physics params from XML.
    """
    # Load Physics
    physics = get_physics_params(xml_path)
    
    clients = {k: v for k, v in device_coords.items() if is_client(k)}
    aps = {k: v for k, v in device_coords.items() if is_ap(k)}
    
    report_data = []
    
    for client_name, (cx, cy) in clients.items():
        for ap_name, (ax, ay) in aps.items():
            
            # Calculate Distance
            dist = math.sqrt((ax - cx)**2 + (ay - cy)**2)
            
            # Calculate RSSI & RCPI
            rssi = calculate_theoretical_rssi(dist, physics)
            
            # Filter noise floor (e.g. < -110 dBm)
            if rssi < -110.0: continue
            
            rcpi = calculate_rcpi(rssi)
            
            report_data.append({
                "Client": client_name,
                "AP": ap_name,
                "RSSI_dBm": rssi,
                "RCPI": rcpi,
                "Distance_m": round(dist, 2)
            })
            
    return report_data
def save_beacon_report(xml_path: str):
    """
    Parses XML, generates beacon report based on physics, and saves to CSV.
    """
    print(f"[INFO] Generating Beacon Report from: {xml_path}")
    
    # 1. Get Coordinates
    device_coords = parse_netsim_xml(xml_path)
    if not device_coords:
        print("[WARN] No device coordinates found.")
        return

    # 2. Generate Data
    data = generate_beacon_report_data(device_coords, xml_path)
    
    if not data:
        print("[WARN] No beacon data generated.")
        return

    # 3. Save
    df = pd.DataFrame(data)
    
    # Optional: Sort by Client and Signal Strength
    df = df.sort_values(by=['Client', 'RSSI_dBm'], ascending=[True, False])
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, "metric_beacon_report.csv")
    
    df.to_csv(out_path, index=False)
    print(f"[INFO] Saved Beacon Report: {out_path}")