import argparse, os, subprocess, pandas as pd
from .io_utils import load_table
from .throughput_metrics import median_downlink_throughput_edge, p50_throughput_all_clients
from .retry_metrics import p95_retry_rate, uplink_per_p95, retry_asymmetry, drop_rate
from .mcs_metrics import uplink_mcs, downlink_mcs
from .supporting_metrics import save_supporting_metrics
from .tcp_metrics import tcp_loss_variance, tcp_rtt
from .device_location import save_location_metrics, save_neighbor_report, save_beacon_report
#from .generate_heatmaps import generate_heatmaps
import time

OUTPUT_DIR = "preprocessing_outputs"
THROUGHPUT_EXE = r"C:\Program Files\NetSim\Standard_v14_4\Docs\Advanced_PlotScripts\Link_Packet_Log\ThroughputCalculator.exe"


def update_link_throughput(csv_file_path, window_size=50, netsim_install_dir=r"C:\Program Files\NetSim\Standard_v14_4"):
    """
    Executes the ThroughputCalculator.exe for Link_Packet_Log with a specified time window.
    
    Args:
        csv_file_path (str): Absolute path to Link_Packet_Log.csv.
        window_size (int): Time window for average throughput calculation in ms (Default: 50).
        netsim_install_dir (str): NetSim installation path.
    """
    
    # 1. Construct the path to the executable for Link Packet Log
    throughput_calculator_exe = os.path.join(
        netsim_install_dir,
        "Docs", 
        "Advanced_PlotScripts", 
        "Link_Packet_Log",  # Changed from Application_Packet_Log
        "ThroughputCalculator.exe"
    )

    # 2. Verification checks
    if not os.path.exists(throughput_calculator_exe):
        print(f"[Error] Calculator not found at: {throughput_calculator_exe}")
        return -1, "Exe Not Found"

    if not os.path.exists(csv_file_path):
        print(f"[Error] CSV file not found at: {csv_file_path}")
        return -1, "CSV Not Found"

    print(f"\n=== Run ThroughputCalculator (Window: {window_size}ms) ===")
    
    # 3. Construct the command arguments securely
    # Using a list avoids the need for manual quoting and shell=True
    calc_cmd = [throughput_calculator_exe, csv_file_path, str(window_size)]
    
    try:
        # Run the process with a timeout to prevent hanging
        calc_proc = subprocess.run(
            calc_cmd,
            capture_output=True,
            text=True,
            timeout=30  # 30 second timeout safety
        )

        # 4. Handle Output and Errors
        #print(f"[ThroughputCalculator] Exit Code: {calc_proc.returncode}")
        
        # if calc_proc.stdout:
        #     print(f"----- Calculator stdout -----\n{calc_proc.stdout.strip()}")
        
        # if calc_proc.stderr:
        #     print(f"----- Calculator stderr -----\n{calc_proc.stderr.strip()}")

        return calc_proc.returncode

    except subprocess.TimeoutExpired:
        print("[ThroughputCalculator] Error: Process Timed out.")
        return -1
    except Exception as e:
        print(f"[ThroughputCalculator] Exception: {e}")
        return -1

def save_metric(df: pd.DataFrame, name: str):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if df.empty:
        print(f"[WARN] {name}: no data")
        return
    df["Metric"] = name
    for col in ["AP", "Client", "Value"]:
        if col not in df.columns:
            df[col] = "" if col in ("AP","Client") else 0.0
    df = df[["Metric","AP","Client","Value"]]
    path = os.path.join(OUTPUT_DIR, f"{name}.csv")
    df.to_csv(path, index=False)
    print(f"[INFO] Saved: {path}")

def run_preprocessing(radio_path, link_path, backoff_path,tcp_cwnd_path, tcp_log_path, xml_path):
    print("calculating throughput")
    update_link_throughput(link_path)
    
    print("[INFO] Loading NetSim logs...")
    radio_df = load_table(radio_path)
    link_df = load_table(link_path)
    backoff_df = load_table(backoff_path)
    cwnd_df = load_table(tcp_cwnd_path)


    print("[INFO] Computing KPIs...")
    save_metric(median_downlink_throughput_edge(radio_df, link_df), "metric_median_downlink_throughput_edge")
    save_metric(p50_throughput_all_clients(link_df),               "metric_p50_throughput")
    save_metric(p95_retry_rate(backoff_df, link_df),               "metric_p95_retry_rate")
    save_metric(uplink_per_p95(backoff_df,link_df),               "metric_uplink_per_p95")
    save_metric(retry_asymmetry(backoff_df, link_df),              "metric_retry_asymmetry")
    save_metric(drop_rate(backoff_df, link_df),                    "metric_drop_rate")
    save_metric(uplink_mcs(radio_df), "metric_uplink_mcs_p50")
    save_metric(downlink_mcs(radio_df), "metric_downlink_mcs_p50")
    save_supporting_metrics(radio_path)
    save_metric(tcp_loss_variance(cwnd_df), "metric_tcp_loss_variance")
    save_metric(tcp_rtt(tcp_log_path, cwnd_df), "metric_tcp_rtt")
    save_location_metrics(xml_path, radio_path)
    save_beacon_report(xml_path)
    save_neighbor_report(xml_path)

    print("[INFO] KPI extraction complete. Outputs in preprocessing_outputs/.")
    return OUTPUT_DIR

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--radio", required=True, help="Path to IEEE_802_11_Radio_Measurements_Log.csv")
    parser.add_argument("--link", required=True, help="Path to Link_Packet_Log.csv")
    parser.add_argument("--backoff", required=True, help="Path to IEEE802_11_Backofflog.csv")
    parser.add_argument("--tcp-cwnd", required=True, help="Path to TCP_Congestion_Window_Log.csv")
    parser.add_argument("--tcp-log", required=True, help="Path to TCP.log")
    parser.add_argument("--xml", required=True, help="Path to Configuration.netsim")
    parser.add_argument("--iteration", required=False, default="1", help="Iteration number for BO loop")
    args = parser.parse_args()

    out_dir = run_preprocessing(args.radio, args.link, args.backoff, args.tcp_cwnd, args.tcp_log, args.xml)


if __name__ == "__main__":
    main()