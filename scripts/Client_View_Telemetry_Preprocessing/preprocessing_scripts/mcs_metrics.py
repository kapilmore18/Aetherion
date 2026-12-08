# mcs_metrics.py — computes per-AP mean MCS (uplink & downlink)
from __future__ import annotations
import pandas as pd
from .helpers import infer_direction, is_ap, is_client

def uplink_mcs(radio_df: pd.DataFrame) -> pd.DataFrame:
    """
    Per-AP mean MCS for uplink frames.
    Uplink is defined where Transmitter is a client and Receiver is an AP.
    """
    req = {"Transmitter Name", "Receiver Name", "MCS Index"}
    missing = req - set(radio_df.columns)
    if missing:
        raise KeyError(f"Radio log missing columns: {missing}")

    df = radio_df.copy()
    df = df[df["Transmitter Name"].apply(is_client) & df["Receiver Name"].apply(is_ap)]
    if df.empty:
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    # mean per-AP over all uplink packets
    per_ap = (
        df.groupby("Receiver Name")["MCS Index"]
          .mean()
          .reset_index()
          .rename(columns={"Receiver Name": "AP", "MCS Index": "Value"})
    )
    per_ap["Metric"] = "uplink_mcs"
    per_ap["Client"] = "mil"
    per_ap["Value"] = per_ap["Value"].round(2)
    return per_ap[["Metric", "AP", "Client", "Value"]]

def downlink_mcs(radio_df: pd.DataFrame) -> pd.DataFrame:
    """
    Per-AP mean MCS for downlink frames.
    Downlink is defined where Transmitter is an AP and Receiver is a client.
    """
    req = {"Transmitter Name", "Receiver Name", "MCS Index"}
    missing = req - set(radio_df.columns)
    if missing:
        raise KeyError(f"Radio log missing columns: {missing}")

    df = radio_df.copy()
    df = df[df["Transmitter Name"].apply(is_ap) & df["Receiver Name"].apply(is_client)]
    if df.empty:
        return pd.DataFrame(columns=["Metric", "AP", "Client", "Value"])

    per_ap = (
        df.groupby("Transmitter Name")["MCS Index"]
          .mean()
          .reset_index()
          .rename(columns={"Transmitter Name": "AP", "MCS Index": "Value"})
    )
    per_ap["Metric"] = "downlink_mcs"
    per_ap["Client"] = "nil"
    per_ap["Value"] = per_ap["Value"].round(2)
    return per_ap[["Metric", "AP", "Client", "Value"]]