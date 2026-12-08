import json
import csv
import os
from preprocessing_scripts.v3 import NetSimConfig

###############################################################################
# 1. NETWORK SUMMARY
###############################################################################
def create_network_summary(config_path, output_json):
    """
    Creates network_summary.json with:
      - AP name
      - tx_power
      - chan_width
      - channel
      - standard
      - clients
    """
    cfg = NetSimConfig(config_path)
    aps = cfg.get_all_access_points()

    summary = {"aps": []}

    for ap in aps:
        phy = ap.get_wireless_phy_params()     # << correct API (dict)
        dl  = ap.get_wireless_datalink_params()

        tx_power  = float(phy.get("TX_POWER", 0))
        chan_width = float(phy.get("CHANNEL_BANDWIDTH", 20))
        channel = int(phy.get("CHANNEL", 1))
        standard = dl.get("STANDARD", "802.11ax")   # usually inside datalink layer

        # find wireless nodes connected via wireless link
        clients = []
        for link in cfg.get_all_links():
            if ap.name in [d["name"] for d in link.devices]:
                for d in link.devices:
                    if d["name"] != ap.name and d["name"].startswith("Wireless_Node"):
                        clients.append(d["name"])

        summary["aps"].append({
            "name": ap.name,
            "tx_power": tx_power,
            "chan_width": chan_width,
            "channel": channel,
            "standard": standard,
            "clients": clients
        })

    with open(output_json, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"[INFO] Created network_summary.json → {output_json}")


###############################################################################
# 2. NEIGHBOURS.JSON
###############################################################################
def create_neighbours_json(config_path, output_json):
    """
    Creates neighbours.json:
      - APs on same channel are considered neighbours
      - Very simple rule, can replace with distance-based later
    """
    cfg = NetSimConfig(config_path)
    aps = cfg.get_all_access_points()

    # Read channels
    channels = {}
    for ap in aps:
        phy = ap.get_wireless_phy_params()
        channels[ap.name] = int(phy.get("CHANNEL", 1))

    neighbours = {}
    for ap in aps:
        my_ch = channels[ap.name]
        nbrs = []
        for other in aps:
            if other.name == ap.name:
                continue
            if channels[other.name] == my_ch:
                nbrs.append(other.name)
        neighbours[ap.name] = nbrs

    with open(output_json, "w") as f:
        json.dump(neighbours, f, indent=2)

    print(f"[INFO] Created neighbours.json → {output_json}")


###############################################################################
# 3. CURRENT_CONFIG.CSV
###############################################################################
def create_current_config(config_path, output_csv):
    """
    Extract current AP tx_power, chan_width, channel into:
      AP,tx_power,chan_width,channel
    """
    cfg = NetSimConfig(config_path)
    aps = cfg.get_all_access_points()

    rows = []

    for ap in aps:
        phy = ap.get_wireless_phy_params()

        rows.append({
            "AP": ap.name.upper(),
            "tx_power": phy.get("TX_POWER", 0),
            "chan_width": phy.get("CHANNEL_BANDWIDTH", 20),
            "channel": phy.get("CHANNEL", 1)
        })

    with open(output_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, ["AP", "tx_power", "chan_width", "channel"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"[INFO] Created current_config.csv → {output_csv}")


###############################################################################
# MAIN (called by wrapper)
###############################################################################
def generate_all(config_path, project_root):
    create_network_summary(config_path, os.path.join(project_root, "network_summary.json"))
    create_neighbours_json(config_path, os.path.join(project_root, "neighbours.json"))
    create_current_config(config_path, os.path.join(project_root, "current_config.csv"))
