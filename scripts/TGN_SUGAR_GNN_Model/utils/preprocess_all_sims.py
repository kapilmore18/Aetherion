#!/usr/bin/env python3
import argparse
from pathlib import Path
import shutil
import subprocess
import pandas as pd
import multiprocessing as mp
import sys
import re
import os
import pyarrow as pa
import pyarrow.parquet as pq

# ---------------------------------------------------------
# Correct mapping from YOUR input filenames to expected ones
# ---------------------------------------------------------
RENAME_MAP = {
    "Application_Packet_Log": "Application_Packet_Log.parquet",
    "Buffer_Occupancy_Log": "Buffer_Occupancy_Log.parquet",
    "IEEE_802_11_Radio_Measurements_Log": "IEEE_802_11_Radio_Measurements_Log.parquet",
    "Link_Packet_Log": "Link_Packet_Log.parquet",
    "IEEE802_11_Backofflog": "IEEE802_11_Backofflog.parquet",
}

# ---------------------------------------------------------
# STEP 1 — Group files by simulation index
# ---------------------------------------------------------
def find_simulations(input_dir: Path):
    sims = {}
    pattern = re.compile(r"step_(\d+)_")

    for f in input_dir.glob("*.*"):
        m = pattern.match(f.name)
        if not m:
            continue
        sim_id = int(m.group(1))
        sims.setdefault(sim_id, []).append(f)

    REQUIRED_KEYS = [
        "Application_Packet_Log",
        "Buffer_Occupancy_Log",
        "IEEE_802_11_Radio_Measurements_Log",
        "Link_Packet_Log",
        "IEEE802_11_Backofflog"
    ]

    valid_sims = {}
    for sim_id, files in sims.items():
        names = [f.name for f in files]
        ok = True
        for key in REQUIRED_KEYS:
            if not any(key in n for n in names):
                ok = False
                break
        if ok:
            valid_sims[sim_id] = files
        else:
            print(f"[SKIP] step_{sim_id}: missing logs → skipping")

    return valid_sims

# ---------------------------------------------------------
# STEP 2 — Map step_* file → expected NetSim filename
# ---------------------------------------------------------
def resolve_target_name(src_file: Path):
    parts = src_file.stem.split("_", 2)
    if len(parts) < 3:
        raise ValueError(f"Unexpected filename format: {src_file.name}")
    name = parts[2]

    for key in RENAME_MAP:
        if key in name:
            return RENAME_MAP[key]

    raise ValueError(f"Unknown file type: {src_file.name}")

# ---------------------------------------------------------
# STEP 3 — Preprocess a single simulation (NO COPYING)
# ---------------------------------------------------------
def run_preprocess_single_sim(sim_id, files, temp_root):

    sim_dir = temp_root / f"sim_{sim_id}"

    if sim_dir.exists():
        shutil.rmtree(sim_dir)
    sim_dir.mkdir(parents=True, exist_ok=True)

    # create symlinks (or hardlinks on windows)
    for f in files:
        target = resolve_target_name(f)
        link_path = sim_dir / target

        if link_path.exists():
            link_path.unlink()

        try:
            link_path.symlink_to(f)
        except:
            os.link(f, link_path)

    out_pq = sim_dir / f"{sim_id}.parquet"

    cmd = [
        sys.executable,
        "utils/preprocess_netsim_to_tgn.py",
        "--input_dir", str(sim_dir),
        "--out_dir", str(sim_dir),
        "--time_window", "0.1",
        "--output", f"{sim_id}.parquet"
    ]

    print(f"[SIM {sim_id}] Running:", " ".join(cmd))
    subprocess.check_call(cmd)

    return out_pq, sim_dir / "id_map.json"

# ---------------------------------------------------------
# STEP 4 — Merge results (STREAMING, FIXED)
# ---------------------------------------------------------
def merge_all_preprocessed(temp_root, dataset):
    print("\n[INFO] Preprocessing complete. Merging results...")

    parquet_files = []
    for sim_dir in sorted(temp_root.glob("sim_*")):
        sim_id = sim_dir.name.split("_")[1]
        tgn_pq = sim_dir / f"{sim_id}.parquet"
        if tgn_pq.exists():
            parquet_files.append(tgn_pq)

    print(f"[INFO] Merging {len(parquet_files)} processed TGN parquet files...")

    out_dir = Path("data")
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"ml_{dataset}.parquet"

    if len(parquet_files) == 0:
        print("[ERR] No processed parquet files found.")
        return

    writer = None
    for i, pfile in enumerate(parquet_files):
        print(f"[MERGE] {i+1}/{len(parquet_files)} → {pfile}")
        table = pq.read_table(pfile)

        if writer is None:
            writer = pq.ParquetWriter(out_path, table.schema)

        writer.write_table(table)

    if writer is not None:
        writer.close()

    print(f"[DONE] Final merged Parquet → {out_path}")

# ---------------------------------------------------------
# STEP 5 — Worker wrapper for multiprocessing
# ---------------------------------------------------------
def worker_process_single(args):
    sim_id, files, temp_root = args
    try:
        run_preprocess_single_sim(sim_id, files, temp_root)
        return sim_id, True, None
    except Exception as e:
        return sim_id, False, str(e)

# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input_dir", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()

    inp = Path(args.input_dir)
    if not inp.exists():
        print(f"[ERROR] input_dir not found: {inp}")
        sys.exit(1)

    temp_root = Path("preprocess_temp")
    if temp_root.exists():
        shutil.rmtree(temp_root)
    temp_root.mkdir(exist_ok=True)

    sims = find_simulations(inp)
    print(f"[INFO] Found {len(sims)} simulations.")

    jobs = [(sid, files, temp_root) for sid, files in sims.items()]

    print(f"[INFO] Starting parallel preprocessing using {args.workers} workers…")
    with mp.Pool(args.workers) as pool:
        results = pool.map(worker_process_single, jobs)

    for sid, ok, err in results:
        if not ok:
            print(f"[ERR] Simulation {sid} failed → {err}")

    merge_all_preprocessed(temp_root, args.dataset)


if __name__ == "__main__":
    main()
