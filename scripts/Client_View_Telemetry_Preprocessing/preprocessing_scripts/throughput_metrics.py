
from __future__ import annotations
import pandas as pd
from .helpers import infer_direction, edge_clients_from_radio
import argparse, os, subprocess, pandas as pd
OUTPUT_DIR = "preprocessing_outputs"
def save_metric(df: pd.DataFrame, name: str):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    if df.empty:
        print(f"[WARN] {name}: no data")
        return

    # Make a safe copy to avoid SettingWithCopyWarning
    df = df.copy()
    df.loc[:, "Metric"] = name

    for col in ["AP", "Client", "Throughput_Mbps"]:
        if col not in df.columns:
            df[col] = "" if col in ("AP", "Client") else 0.0

    df = df[["Metric", "AP", "Client", "Throughput_Mbps"]]

    path = os.path.join(OUTPUT_DIR, f"{name}.csv")
    df.to_csv(path, index=False)
    print(f"[INFO] Saved: {path}")


def _per_client_downlink_tput(link_df: pd.DataFrame) -> pd.DataFrame:
    """
    Computes throughput by averaging the 'Throughput(Mbps)' column.
    This represents the average performance experienced by packets while the link was active.
    """
    THROUGHPUT_THRESHOLD = 0.05
    
    # 1. Verify Column Exists
    # We rely on 'Throughput(Mbps)' which is populated by the ThroughputCalculator.exe
    if "Throughput(Mbps)" not in link_df.columns:
         raise KeyError("Column 'Throughput(Mbps)' missing. Please run ThroughputCalculator.exe first.")

    df = link_df.copy()
    
    # 2. Filter for Downlink (AP -> Client)
    df = infer_direction(df)
    down = df[df["_dir"] == "downlink"].copy()

    if down.empty:
        return pd.DataFrame(columns=["AP", "Client", "Throughput_Mbps"])

    # 3. Calculate Mean Throughput per Client
    # We simply take the mean of the column for each flow
    grouped = down.groupby(["Transmitter", "Receiver"], as_index=False)["Throughput(Mbps)"].mean()

    # 4. Rename for consistency
    grouped = grouped.rename(columns={
        "Transmitter": "AP", 
        "Receiver": "Client",
        "Throughput(Mbps)": "Throughput_Mbps"
    })

    # 5. Filter & Format
    grouped = grouped[grouped["Throughput_Mbps"] >= THROUGHPUT_THRESHOLD]
    grouped["Throughput_Mbps"] = grouped["Throughput_Mbps"].round(4)
    
    return grouped[["AP", "Client", "Throughput_Mbps"]]



def median_downlink_throughput_edge(radio_df: pd.DataFrame, link_df: pd.DataFrame) -> pd.DataFrame:
    """Per-AP median downlink throughput for edge clients (RSSI -70 to -65)."""
    radio_df = radio_df.copy(deep=True)
    link_df = link_df.copy(deep=True)

    edge_map = edge_clients_from_radio(radio_df)   # dict: AP → list of edge clients
    per_client = _per_client_downlink_tput(link_df)
    # print(edge_map)

    if per_client.empty or not edge_map:
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    rows = []
    for ap, edges in edge_map.items():
        if not edges:
            continue
    # filter throughput df
        sub = per_client[(per_client["AP"] == ap) &
            (per_client["Client"].isin(edges))]

        if sub.empty:
            continue

        val = sub["Throughput_Mbps"].median()
        rows.append({"Metric": "median_downlink_throughput_edge",
            "AP": ap,
            "Client": "nil",
            "Value": round(val, 4)})

    return pd.DataFrame(rows)



def p50_throughput_all_clients(link_df: pd.DataFrame) -> pd.DataFrame:
    """Per-AP P50 (median) throughput across all clients."""
    link_df = link_df.copy(deep=True)
    per_client = _per_client_downlink_tput(link_df)
    if per_client.empty:
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    per_ap = (
        per_client.groupby("AP", as_index=False)["Throughput_Mbps"]
        .median()
        .rename(columns={"Throughput_Mbps": "Value"})
    )
    per_ap["Metric"] = "p50_throughput_all_clients"
    per_ap["Client"] = "nil"
    per_ap["Value"] = per_ap["Value"].round(4)
    return per_ap[["Metric", "AP", "Client", "Value"]]

