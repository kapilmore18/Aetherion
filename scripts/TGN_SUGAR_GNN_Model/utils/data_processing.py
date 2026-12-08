# utils/data_processing.py
# Patched get_data() to load combined parquet ml_<dataset>.parquet
# (Minimal change from CSV -> Parquet)

import numpy as np
import pandas as pd
import random

class Data:
    def __init__(self, sources, destinations, timestamps, edge_idxs=None, labels=None):
        self.sources = sources
        self.destinations = destinations
        self.timestamps = timestamps
        self.edge_idxs = edge_idxs
        self.labels = labels
        self.n_interactions = len(sources)
        self.unique_nodes = set(sources) | set(destinations)
        self.n_unique_nodes = len(self.unique_nodes)

def compute_time_statistics(sources, destinations, timestamps):
    last_timestamp_sources = dict()
    last_timestamp_dst = dict()
    all_timediffs_src = []
    all_timediffs_dst = []
    for k in range(len(sources)):
        source_id = sources[k]
        dest_id = destinations[k]
        c_timestamp = timestamps[k]
        if source_id not in last_timestamp_sources:
            last_timestamp_sources[source_id] = 0
        if dest_id not in last_timestamp_dst:
            last_timestamp_dst[dest_id] = 0
        all_timediffs_src.append(c_timestamp - last_timestamp_sources[source_id])
        all_timediffs_dst.append(c_timestamp - last_timestamp_dst[dest_id])
        last_timestamp_sources[source_id] = c_timestamp
        last_timestamp_dst[dest_id] = c_timestamp
    assert len(all_timediffs_src) == len(sources)
    assert len(all_timediffs_dst) == len(sources)
    mean_time_shift_src = np.mean(all_timediffs_src)
    std_time_shift_src = np.std(all_timediffs_src)
    mean_time_shift_dst = np.mean(all_timediffs_dst)
    std_time_shift_dst = np.std(all_timediffs_dst)

    return mean_time_shift_src, std_time_shift_src, mean_time_shift_dst, std_time_shift_dst

import pyarrow.dataset as ds

def get_data(dataset_name, val_ratio=0.15, test_ratio=0.15, randomize_features=False):
    import pyarrow.dataset as ds
    import numpy as np
    from pathlib import Path

    pq_path = f'./data/ml_{dataset_name}.parquet'
    print(f"[data_processing] Loading Parquet (memmap streaming): {pq_path}")

    dataset = ds.dataset(pq_path, format="parquet")
    schema = dataset.schema
    cols = schema.names
    feature_cols = [c for c in cols if c not in ("src", "dst", "timestamp")]
    feature_dim = len(feature_cols)

    print(f"[data_processing] feature_dim = {feature_dim}")

    # ---------- PASS 1: count rows ----------
    scanner = ds.Scanner.from_dataset(
        dataset,
        columns=["src", "dst", "timestamp"] + feature_cols,
        use_threads=True
    )
    total_rows = 0
    for batch in scanner.to_batches():
        total_rows += batch.num_rows

    print(f"[data_processing] total_rows = {total_rows}")

    # ---------- prepare memmap output ----------
    out_dir = Path("data")
    out_dir.mkdir(exist_ok=True)

    src_path  = out_dir / f"src_{dataset_name}.npy"
    dst_path  = out_dir / f"dst_{dataset_name}.npy"
    ts_path   = out_dir / f"ts_{dataset_name}.npy"
    feat_path = out_dir / f"features_{dataset_name}.dat"

    src_mm  = np.memmap(src_path,  dtype=np.int64,    mode="w+", shape=(total_rows,))
    dst_mm  = np.memmap(dst_path,  dtype=np.int64,    mode="w+", shape=(total_rows,))
    ts_mm   = np.memmap(ts_path,   dtype=np.float64,  mode="w+", shape=(total_rows,))
    feat_mm = np.memmap(feat_path, dtype=np.float32,  mode="w+", shape=(total_rows, feature_dim))

    # ---------- PASS 2: write batches into memmap ----------
    scanner = ds.Scanner.from_dataset(
        dataset,
        columns=["src", "dst", "timestamp"] + feature_cols,
        use_threads=True
    )
    write_ptr = 0

    for i, batch in enumerate(scanner.to_batches()):
        n = batch.num_rows
        src_arr = batch.column("src").to_numpy().astype(np.int64)
        dst_arr = batch.column("dst").to_numpy().astype(np.int64)
        ts_arr  = batch.column("timestamp").to_numpy().astype(np.float64)

        # fill memmaps
        src_mm[write_ptr:write_ptr+n] = src_arr
        dst_mm[write_ptr:write_ptr+n] = dst_arr
        ts_mm[write_ptr:write_ptr+n]  = ts_arr

        # features one batch
        fb = np.empty((n, feature_dim), dtype=np.float32)
        for j, col_name in enumerate(feature_cols):
            fb[:, j] = batch.column(col_name).to_numpy().astype(np.float32)

        feat_mm[write_ptr:write_ptr+n, :] = fb
        write_ptr += n

        if i % 200 == 0:
            print(f"  streamed {i} batches... {write_ptr}/{total_rows}")

    # ensure flush
    src_mm.flush(); dst_mm.flush(); ts_mm.flush(); feat_mm.flush()

    # ---------- reopen memmaps in read mode ----------
    src = np.memmap(src_path,  dtype=np.int64,    mode="r", shape=(total_rows,))
    dst = np.memmap(dst_path,  dtype=np.int64,    mode="r", shape=(total_rows,))
    ts  = np.memmap(ts_path,   dtype=np.float64,  mode="r", shape=(total_rows,))
    features = np.memmap(feat_path, dtype=np.float32, mode="r", shape=(total_rows, feature_dim))

    # ---------- sort by timestamp ----------
    order = np.argsort(ts)
    src = src[order]
    dst = dst[order]
    ts  = ts[order]
    features = features[order]

    # ---------- SPLIT ----------
    val_time = np.quantile(ts, 1 - (val_ratio + test_ratio))
    test_time = np.quantile(ts, 1 - test_ratio)

    train_mask = ts <= val_time
    val_mask   = (ts > val_time) & (ts <= test_time)
    test_mask  = ts > test_time

    print(f"[data_processing] Events = {len(ts)}")
    print(f"[data_processing] Train={train_mask.sum()}  Val={val_mask.sum()}  Test={test_mask.sum()}")

    return {
        "src": src,
        "dst": dst,
        "ts": ts,
        "features": features,      # <-- memmap but identical interface
        "train_mask": train_mask,
        "val_mask": val_mask,
        "test_mask": test_mask,
        "feature_cols": feature_cols,
        "feature_dim": feature_dim,
    }
