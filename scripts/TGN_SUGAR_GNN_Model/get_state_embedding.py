# #!/usr/bin/env python3
# """
# get_state_embedding.py
# Compute AP embeddings for a NEW NetSim log directory (debug or RL loop).

# Steps performed:
# 1. Run preprocessing (same as run_full_pipeline step 1)
# 2. Load the temporary CSV
# 3. Use trained TGN encoder to generate embeddings for 5 APs
# 4. Save embeddings to numpy file
# """

# import argparse
# import subprocess
# import pandas as pd
# import numpy as np
# import json
# import os
# import sys
# from pathlib import Path

# # IMPORTANT: This import already exists in your project
# from modules.embedding_module import load_embedding_model


# # -----------------------------------------------------------------------------
# # STEP 1 — Run preprocessing automatically
# # -----------------------------------------------------------------------------
# def run_preprocess(log_dir, output_csv):
#     """
#     Calls utils/preprocess_netsim_to_tgn.py exactly like full pipeline.
#     Writes output CSV to output_csv.
#     """
#     cmd = [
#         sys.executable,
#         "utils/preprocess_netsim_to_tgn.py",
#         "--input_dir", log_dir,
#         "--out_dir", ".",
#         "--time_window", "1",
#         "--output", output_csv
#     ]

#     print("[STATE] Running preprocessing:\n    ", " ".join(cmd))
#     subprocess.check_call(cmd)

#     if not Path(output_csv).exists():
#         raise FileNotFoundError("❌ Preprocessing failed: CSV not generated")

#     df = pd.read_csv(output_csv)
#     print(f"[STATE] Preprocess OK: {len(df)} rows")
#     return df


# # -----------------------------------------------------------------------------
# # STEP 2 — Extract TGN embeddings (encoder_fn + AP averaging)
# # -----------------------------------------------------------------------------
# def extract_tgn_embeddings(df, encoder_fn, emb_dim):
#     """
#     encoder_fn : numpy -> numpy embedding function (from load_embedding_model)

#     Returns dict {AP_name : emb_vector}
#     """

#     feature_cols = [c for c in df.columns if c not in ["src", "dst", "timestamp"]]

#     # Detect APs from id_map.json created by preprocessing
#     if not Path("id_map.json").exists():
#         raise FileNotFoundError("id_map.json not found after preprocessing")

#     with open("id_map.json", "r") as f:
#         id_map = json.load(f)

#     ap_names = sorted([n for n in id_map.keys() if "access" in n.lower()])
#     ap_ids = [id_map[n] for n in ap_names]

#     print("[STATE] APs detected:", ap_names)

#     ap_emb = {}

#     for ap_name, ap_id in zip(ap_names, ap_ids):

#         sub = df[(df["src"] == ap_id) | (df["dst"] == ap_id)]
#         feats = sub[feature_cols].to_numpy(dtype=np.float32)

#         if len(feats) == 0:
#             ap_emb[ap_name] = np.zeros(emb_dim, dtype=np.float32)
#             continue

#         # main embedding step
#         z = encoder_fn(feats)        # numpy (N, D)
#         emb = z.mean(axis=0)         # vector (D,)

#         ap_emb[ap_name] = emb

#     return ap_emb


# # -----------------------------------------------------------------------------
# # MAIN
# # -----------------------------------------------------------------------------
# def main():
#     parser = argparse.ArgumentParser()
#     parser.add_argument("--log_dir", required=True,
#                         help="Folder containing fresh NetSim logs")
#     parser.add_argument("--emb_dim", type=int, default=100)
#     args = parser.parse_args()

#     temp_csv = "ml_temp_state.csv"

#     # STEP A — PREPROCESS THE NEW LOGS
#     df = run_preprocess(args.log_dir, temp_csv)

#     # STEP B — LOAD TRAINED TGN ENCODER (FUNCTION)
#     encoder_path = Path("saved_models/wifi_run-mywifi.pth")
#     if not encoder_path.exists():
#         raise FileNotFoundError("❌ TGN encoder not found at saved_models/wifi_run-mywifi.pth")

#     print("[STATE] Loading TGN encoder (function)...")

#     feature_cols = [c for c in df.columns if c not in ["src", "dst", "timestamp"]]

#     encoder_fn = load_embedding_model(
#         checkpoint_path=str(encoder_path),
#         input_dim=len(feature_cols),
#         embedding_dim=args.emb_dim,
#         device="cpu"       # CPU only for RL loop
#     )

#     # STEP C — GET EMBEDDINGS
#     print("[STATE] Extracting AP embeddings...")
#     ap_emb = extract_tgn_embeddings(df, encoder_fn, args.emb_dim)

#     # STEP D — SAVE OUTPUT
#     out_path = "state_embeddings.npy"
#     np.save(out_path, ap_emb)

#     print("[STATE] Saved state embeddings →", out_path)
#     print("[STATE] Done.")


# if __name__ == "__main__":
#     main()

#!/usr/bin/env python3

# '''Version 2'''
# """
# get_state_embedding.py

# Quick end-to-end for a single new simulation iteration (debug mode).
# - Runs preprocessing (utils/preprocess_netsim_to_tgn.py) to produce ml_temp_state.csv + id_map.json
# - Loads trained encoder (saved_models/<prefix>-<data>.pth)
# - Extracts AP embeddings by mean pooling encoder outputs for each AP over events
# - Saves embeddings to embeddings_<data>.npy (dict of ap_name -> vector)

# Important: Uses the preprocess script in utils/.
# """

# import argparse
# import subprocess
# import json
# from pathlib import Path
# import numpy as np
# import pandas as pd
# import torch
# from modules.embedding_module import load_embedding_model

# def run_preprocess(log_dir, temp_csv, time_window=0.1):
#     cmd = [
#         "python", "utils/preprocess_netsim_to_tgn.py",
#         "--input_dir", log_dir,
#         "--out_dir", ".",
#         "--time_window", str(time_window),
#         "--output", temp_csv
#     ]
#     print("[STATE] Running preprocessing:")
#     print("   ", " ".join(cmd))
#     subprocess.check_call(cmd)
#     return temp_csv

# def build_ap_embeddings(csv_path, idmap_path, encoder_fn, emb_dim, device, max_timesteps=None):
#     print("[STATE] Loading CSV:", csv_path)
#     df = pd.read_csv(csv_path)
#     with open(idmap_path, "r") as f:
#         id_map = json.load(f)

#     # ap names from id_map where name looks like AP
#     ap_names = sorted([n for n in id_map.keys() if "access" in n.lower() or "ap_" in n.lower() or "access_point" in n.lower()])
#     if not ap_names:
#         # fallback: assume small-numbered node ids correspond to APs? then fallback to unique src/dst mapping
#         print("[WARN] No AP names detected in id_map by heuristics.")
#         ap_names = sorted(list(id_map.keys()))[:5]

#     print(f"[STATE] Found APs: {ap_names}")

#     # feature columns (all except src,dst,timestamp)
#     feature_cols = [c for c in df.columns if c not in ["src","dst","timestamp"]]
#     feature_dim = len(feature_cols)
#     print(f"[STATE] feature dim = {feature_dim}")

#     ap_embeddings = {}
#     for ap in ap_names:
#         # map ap name -> id
#         ap_id = id_map.get(ap, None)
#         if ap_id is None:
#             print(f"[WARN] AP {ap} not in id_map")
#             continue
#         mask = (df["src"] == ap_id) | (df["dst"] == ap_id)
#         sub = df.loc[mask, feature_cols].to_numpy(dtype=np.float32)
#         if len(sub) == 0:
#             emb = np.zeros(emb_dim, dtype=np.float32)
#         else:
#             # encoder_fn can be either a module or a function (handle both)
#             if hasattr(encoder_fn, "__call__") and not isinstance(encoder_fn, torch.nn.Module):
#                 # encode_fn returns numpy
#                 z = encoder_fn(sub)
#                 emb = z.mean(axis=0)
#             else:
#                 # encoder is a torch module (returns z,recon or z)
#                 x = torch.tensor(sub, dtype=torch.float32, device=device)
#                 with torch.no_grad():
#                     out = encoder_fn(x)
#                     if isinstance(out, tuple) or isinstance(out, list):
#                         z = out[0]
#                     else:
#                         z = out
#                     z = z.detach().cpu().numpy()
#                 emb = z.mean(axis=0)
#         ap_embeddings[ap] = emb.astype(np.float32)
#     return ap_embeddings

# def main():
#     p = argparse.ArgumentParser()
#     p.add_argument("--log_dir", required=True)
#     p.add_argument("--data", required=True, help="dataset name, e.g. mywifi")
#     p.add_argument("--save_prefix", default="wifi_run")
#     p.add_argument("--emb_dim", type=int, default=100)
#     p.add_argument("--device", default="cpu")
#     p.add_argument("--max_timesteps", type=int, default=None, help="not used in quick run")
#     args = p.parse_args()

#     device = torch.device(args.device if torch.cuda.is_available() else "cpu")

#     temp_csv = f"ml_temp_state.csv"
#     # 1) run preprocess
#     run_preprocess(args.log_dir, temp_csv, time_window=1.0)

#     # 2) check files
#     csv_path = Path(temp_csv)
#     idmap_path = Path("id_map.json")
#     encoder_path = Path(f"saved_models/{args.save_prefix}-{args.data}.pth")
#     if not csv_path.exists():
#         raise FileNotFoundError(f"CSV not found: {csv_path}")
#     if not idmap_path.exists():
#         raise FileNotFoundError("id_map.json not found in current dir (preprocess should write it).")
#     if not encoder_path.exists():
#         raise FileNotFoundError(f"encoder model not found: {encoder_path}")

#     # 3) load encoder (could return a callable or a module)
#     encoder_loaded = load_embedding_model(
#         checkpoint_path=encoder_path,
#         input_dim=len([c for c in pd.read_csv(csv_path, nrows=1).columns if c not in ["src","dst","timestamp"]]),
#         embedding_dim=args.emb_dim,
#         device=args.device
#     )

#     # If load_embedding_model returned (module, fn) or function, handle that
#     if isinstance(encoder_loaded, tuple) or isinstance(encoder_loaded, list):
#         # first element is module or encode_fn; try to find module
#         encoder_module = encoder_loaded[0]
#         encode_fn = encoder_loaded[1] if len(encoder_loaded) > 1 else None
#     else:
#         # could be module or function
#         if isinstance(encoder_loaded, torch.nn.Module):
#             encoder_module = encoder_loaded
#             encode_fn = None
#         else:
#             encoder_module = None
#             encode_fn = encoder_loaded

#     if encoder_module is not None:
#         encoder_module = encoder_module.to(device)
#         encoder_module.eval()
#         encoder_for_use = encoder_module
#     else:
#         encoder_for_use = encode_fn

#     # 4) build embeddings
#     ap_embeddings = build_ap_embeddings(csv_path, idmap_path, encoder_for_use, args.emb_dim, device, max_timesteps=args.max_timesteps)

#     # 5) save embeddings
#     out_path = Path(f"embeddings_{args.data}.npz")
#     # save as .npz: keys -> arrays
#     np.savez_compressed(out_path, **ap_embeddings)
#     print("[STATE] Saved embeddings ->", out_path)
#     # also print a small sanity check
#     keys = list(ap_embeddings.keys())
#     print("Keys found:", keys)
#     if keys:
#         k0 = keys[0]
#         print(f"Shape/Type of {k0}:", type(ap_embeddings[k0]))
#         print(ap_embeddings[k0][:10])

# if __name__ == "__main__":
#     main()

# '''Version 3'''
# import argparse
# import subprocess
# import json
# from pathlib import Path
# import numpy as np
# import pandas as pd
# import torch
# import sys

# from modules.embedding_module import load_embedding_model


# # -------------------------------------------------------------------------
# # Preprocess (Using correct Python + correct time_window)
# # -------------------------------------------------------------------------
# def run_preprocess(log_dir, temp_csv, time_window=0.1):
#     cmd = [
#         sys.executable, "utils/preprocess_netsim_to_tgn.py",
#         "--input_dir", log_dir,
#         "--out_dir", ".",
#         "--time_window", str(time_window),
#         "--output", temp_csv
#     ]
#     print("[STATE] Running preprocessing:")
#     print("   ", " ".join(cmd))
#     subprocess.check_call(cmd)
#     return temp_csv


# # -------------------------------------------------------------------------
# # Optional batched encoding for speed (GPU/CPU)
# # -------------------------------------------------------------------------
# def encode_in_batches(encoder_module, data, device, batch=1024):
#     z_all = []
#     for i in range(0, len(data), batch):
#         x = torch.tensor(
#             data[i:i+batch], dtype=torch.float32, device=device
#         )
#         with torch.no_grad():
#             out = encoder_module(x)
#             if isinstance(out, (list, tuple)):
#                 out = out[0]
#             z_all.append(out.detach().cpu().numpy())
#     return np.concatenate(z_all, axis=0)


# # -------------------------------------------------------------------------
# # Build AP embeddings
# # -------------------------------------------------------------------------
# def build_ap_embeddings(csv_path, idmap_path, encoder_fn, emb_dim, device, max_timesteps=None):
#     print("[STATE] Loading CSV:", csv_path)
#     df = pd.read_csv(csv_path)

#     # apply timesteps limit here
#     if max_timesteps is not None:
#         df = df.iloc[:max_timesteps]

#     with open(idmap_path, "r") as f:
#         id_map = json.load(f)

#     # Improved AP detection
#     ap_names = [
#         name for name in id_map
#         if name.lower().startswith("ap")
#         or "access" in name.lower()
#     ]

#     if not ap_names:
#         print("[WARN] No AP names detected, falling back to first 5 nodes.")
#         ap_names = sorted(list(id_map.keys()))[:5]

#     print(f"[STATE] Found APs: {ap_names}")

#     # feature columns are everything except src/dst/timestamp
#     feature_cols = [c for c in df.columns if c not in ["src", "dst", "timestamp"]]
#     feature_dim = len(feature_cols)
#     print(f"[STATE] feature dim = {feature_dim}")

#     ap_embeddings = {}

#     for ap in ap_names:
#         ap_id = id_map.get(ap, None)
#         if ap_id is None:
#             print(f"[WARN] AP {ap} not found in id_map")
#             continue

#         mask = (df["src"] == ap_id) | (df["dst"] == ap_id)
#         sub = df.loc[mask, feature_cols].to_numpy(dtype=np.float32)

#         if len(sub) == 0:
#             emb = np.zeros(emb_dim, dtype=np.float32)
#         else:
#             # if encoder_fn is a module → batch it
#             if isinstance(encoder_fn, torch.nn.Module):
#                 z = encode_in_batches(encoder_fn, sub, device)
#             else:
#                 # callable returning numpy
#                 z = encoder_fn(sub)
#             emb = z.mean(axis=0)

#         ap_embeddings[ap] = emb.astype(np.float32)

#     return ap_embeddings


# # -------------------------------------------------------------------------
# # MAIN
# # -------------------------------------------------------------------------
# def main():
#     p = argparse.ArgumentParser()
#     p.add_argument("--log_dir", required=True)
#     p.add_argument("--data", required=True)
#     p.add_argument("--save_prefix", default="wifi_run")
#     p.add_argument("--emb_dim", type=int, default=100)
#     p.add_argument("--device", default="cpu")
#     p.add_argument("--max_timesteps", type=int, default=None)
#     args = p.parse_args()

#     device = torch.device(args.device if torch.cuda.is_available() else "cpu")

#     temp_csv = "ml_temp_state.csv"

#     # Step 1: preprocess logs (uses window=0.1 now)
#     run_preprocess(args.log_dir, temp_csv, time_window=0.1)

#     # Check expected files
#     csv_path = Path(temp_csv)
#     idmap_path = Path("id_map.json")
#     encoder_path = Path(f"saved_models/{args.save_prefix}-{args.data}.pth")

#     if not csv_path.exists():
#         raise FileNotFoundError(f"CSV not found: {csv_path}")
#     if not idmap_path.exists():
#         raise FileNotFoundError("id_map.json not found (preprocessing should generate it)")
#     if not encoder_path.exists():
#         raise FileNotFoundError(f"Encoder model not found: {encoder_path}")

#     # Load encoder
#     encoder_loaded = load_embedding_model(
#         checkpoint_path=encoder_path,
#         input_dim=len([c for c in pd.read_csv(csv_path, nrows=1).columns if c not in ["src", "dst", "timestamp"]]),
#         embedding_dim=args.emb_dim,
#         device=args.device
#     )

#     # Determine if load returned (module, fn) or single object
#     if isinstance(encoder_loaded, (tuple, list)):
#         encoder_module = encoder_loaded[0]
#         encode_fn = encoder_loaded[1] if len(encoder_loaded) > 1 else None
#     else:
#         encoder_module = encoder_loaded if isinstance(encoder_loaded, torch.nn.Module) else None
#         encode_fn = encoder_loaded if encoder_module is None else None

#     if encoder_module is not None:
#         encoder_module = encoder_module.to(device)
#         encoder_module.eval()
#         encoder_for_use = encoder_module
#     else:
#         encoder_for_use = encode_fn

#     # Step 4: build embeddings
#     ap_embeddings = build_ap_embeddings(
#         csv_path, idmap_path, encoder_for_use,
#         args.emb_dim, device,
#         max_timesteps=args.max_timesteps
#     )

#     # Step 5: save embeddings
#     out_path = Path(f"embeddings_{args.data}.npz")
#     np.savez_compressed(out_path, **ap_embeddings)
#     print("[STATE] Saved embeddings ->", out_path)

#     keys = list(ap_embeddings.keys())
#     print("Keys:", keys)
#     if keys:
#         k0 = keys[0]
#         print(f"Sample {k0}:", ap_embeddings[k0][:10])


# if __name__ == "__main__":
#     main()

#!/usr/bin/env python3
# import argparse
# from pathlib import Path
# import numpy as np
# import pandas as pd
# import json
# import torch

# from modules.embedding_module import AutoEncoder
# from modules.sugar_model import SubgraphPooler


# # -------------------------------------------------------------
# # Load trained encoder
# # -------------------------------------------------------------
# @torch.no_grad()
# def load_encoder(model_path, input_dim, emb_dim, device):
#     model = AutoEncoder(
#         input_dim=input_dim,
#         embedding_dim=emb_dim,
#         hidden=128
#     ).to(device)

#     model.load_state_dict(torch.load(model_path, map_location=device))
#     model.eval()
#     return model.encoder


# # -------------------------------------------------------------
# # Helper: Load parquet or csv automatically
# # -------------------------------------------------------------
# def load_df(path):
#     if path.suffix == ".csv":
#         return pd.read_csv(path)
#     elif path.suffix == ".parquet":
#         return pd.read_parquet(path)
#     else:
#         raise ValueError(f"Unsupported file type: {path}")


# # -------------------------------------------------------------
# # SINGLE STEP EMBEDDING
# # -------------------------------------------------------------
# @torch.no_grad()
# def get_embeddings_for_step(df, id_map, encoder, pooler, emb_dim, device):

#     feat_cols = [c for c in df.columns if c not in ("src", "dst", "timestamp")]

#     # extract AP names from id_map
#     ap_names = [
#         n for n in id_map
#         if n.lower().startswith("ap") or "access" in n.lower()
#     ]
#     ap_ids = [id_map[n] for n in ap_names]

#     # group by timestamp
#     grouped = df.groupby("timestamp")

#     ap_emb_final = {ap: [] for ap in ap_names}

#     for ts, g in grouped:

#         H_rows = []
#         for ap in ap_names:
#             ap_id = id_map[ap]
#             sub = g[(g["src"] == ap_id) | (g["dst"] == ap_id)]
#             feats = sub[feat_cols].to_numpy(dtype=np.float32)

#             if len(feats) == 0:
#                 H_rows.append(torch.zeros(emb_dim, device=device))
#             else:
#                 x = torch.tensor(feats, dtype=torch.float32, device=device)
#                 z = encoder(x)
#                 H_rows.append(z.mean(dim=0))

#         H = torch.stack(H_rows, dim=0)

#         pooled, _ = pooler(H)
#         pooled_vec = pooled.mean(dim=0).cpu().numpy()

#         for ap in ap_names:
#             ap_emb_final[ap].append(pooled_vec)

#     # final aggregation
#     final = {ap: np.mean(np.stack(v), axis=0) for ap, v in ap_emb_final.items()}
#     return final


# # -------------------------------------------------------------
# # MAIN
# # -------------------------------------------------------------
# def main():
#     p = argparse.ArgumentParser()
#     p.add_argument("--root", required=True, help="Folder containing step_xxxxxx folders")
#     p.add_argument("--save_prefix", default="wifi_run")
#     p.add_argument("--data", default="mywifi")
#     p.add_argument("--emb_dim", type=int, default=20)
#     p.add_argument("--device", default="cpu")
#     args = p.parse_args()

#     device = torch.device(args.device if torch.cuda.is_available() else "cpu")

#     root = Path(args.root)
#     step_folders = sorted([p for p in root.glob("step_*") if p.is_dir()])
#     print(f"[INFO] Found {len(step_folders)} step folders")

#     # ---------------------------------------------------------
#     # Load models
#     # ---------------------------------------------------------
#     encoder_path = Path(f"saved_models/{args.save_prefix}-{args.data}.pth")
#     sugar_path   = Path(f"saved_models/sugar-{args.save_prefix}-{args.data}.pth")

#     # Detect file type in first folder
#     test_folder = step_folders[0]
#     parquet_files = list(test_folder.glob("*.parquet"))
#     csv_files     = list(test_folder.glob("*.csv"))

#     if parquet_files:
#         test_file = parquet_files[0]
#     elif csv_files:
#         test_file = csv_files[0]
#     else:
#         raise RuntimeError("No parquet or CSV found in first step folder!")

#     df_tmp = load_df(test_file)
#     feat_cols = [c for c in df_tmp.columns if c not in ("src", "dst", "timestamp")]
#     input_dim = len(feat_cols)

#     encoder = load_encoder(encoder_path, input_dim, args.emb_dim, device)

#     pooler = SubgraphPooler(emb_dim=args.emb_dim, k=5).to(device)
#     pooler.load_state_dict(torch.load(sugar_path, map_location=device))
#     pooler.eval()

#     # ---------------------------------------------------------
#     # Process each step folder
#     # ---------------------------------------------------------
#     for step in step_folders:

#         print(f"[STEP] Processing {step.name} ...")

#         # find parquet or csv
#         pq = list(step.glob("*.parquet"))
#         cs = list(step.glob("*.csv"))

#         if pq:
#             data_file = pq[0]
#         elif cs:
#             data_file = cs[0]
#         else:
#             print(f"[WARN] No data file found in {step}, skipping.")
#             continue

#         # load dataframe
#         df = load_df(data_file)

#         # load id_map.json
#         idmap_path = step / "id_map.json"
#         if not idmap_path.exists():
#             print(f"[WARN] id_map.json missing in {step}, skipping.")
#             continue

#         with open(idmap_path, "r") as f:
#             id_map = json.load(f)

#         # compute embeddings
#         emb = get_embeddings_for_step(
#             df, id_map,
#             encoder, pooler,
#             args.emb_dim, device
#         )

#         out_path = step / "embeddings.npz"
#         np.savez_compressed(out_path, **emb)

#         print(f"[OK] Saved embeddings → {out_path}")


# if __name__ == "__main__":
#     main()

#!/usr/bin/env python3
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import json
from multiprocessing import Pool

# ------------------------------------------
# GLOBALS (initialized inside worker)
# ------------------------------------------
DEVICE = None
ENC_PATH = None
POOL_PATH = None
DATA_NAME = None
EMB_DIM = None
ENCODER = None
POOLER = None


# ============================================================
# Load encoder lazily AFTER seeing input_dim
# ============================================================
def build_encoder(input_dim):
    from modules.embedding_module import AutoEncoder
    model = AutoEncoder(input_dim=input_dim, embedding_dim=EMB_DIM, hidden=128)
    model.load_state_dict(torch.load(ENC_PATH, map_location="cpu"))
    model.to(DEVICE)
    model.eval()
    return model.encoder


# ============================================================
# Pooler -> ALWAYS CPU (GPU will instantly OOM)
# ============================================================
def load_pooler():
    from modules.sugar_model import SubgraphPooler
    pool = SubgraphPooler(emb_dim=EMB_DIM, k=5)
    pool.load_state_dict(torch.load(POOL_PATH, map_location="cpu"))
    pool.eval()
    return pool


# ============================================================
# Worker initializer
# ============================================================
def worker_init(enc_path, pool_path, data_name, emb_dim, device):
    global DEVICE, ENC_PATH, POOL_PATH, DATA_NAME, EMB_DIM, POOLER, ENCODER

    DEVICE = torch.device(device if torch.cuda.is_available() else "cpu")
    ENC_PATH = enc_path
    POOL_PATH = pool_path
    DATA_NAME = data_name
    EMB_DIM = emb_dim

    POOLER = load_pooler()   # always CPU
    ENCODER = None           # built lazily in worker


# ============================================================
# Process one step_xxxxxx folder
# ============================================================
def process_step(step_folder):
    global ENCODER

    step = Path(step_folder)
    parquet_path = step / "mywifi.parquet"
    idmap_path   = step / "id_map.json"

    if not parquet_path.exists():
        return f"[SKIP] {step.name}: missing parquet"

    df = pd.read_parquet(parquet_path)

    # Load id map
    with open(idmap_path, "r") as f:
        id_map = json.load(f)

    # Detect ONLY APs
    ap_names = sorted(
        [name for name in id_map if name.lower().startswith("access_point_")]
    )
    ap_ids = [id_map[n] for n in ap_names]

    feat_cols = [c for c in df.columns if c not in ("src", "dst", "timestamp")]
    input_dim = len(feat_cols)

    # Build encoder lazily once per worker
    if ENCODER is None:
        ENCODER = build_encoder(input_dim)

    result = {}

    # ==========================================================
    # PROCESS EACH AP → CHUNKED ENCODING & CHUNKED POOLING
    # ==========================================================
    CHUNK = 4096  # prevents OOM

    for ap_name, ap_id in zip(ap_names, ap_ids):

        sub = df[(df["src"] == ap_id) | (df["dst"] == ap_id)]
        if len(sub) == 0:
            result[ap_name] = np.zeros(EMB_DIM, dtype=np.float32)
            continue

        feats_np = sub[feat_cols].to_numpy(dtype=np.float32)
        n = len(feats_np)

        pooled_chunks = []

        # --------------------------
        # CHUNKED ENCODING + SAFE POOLING
        # --------------------------
        for i in range(0, n, CHUNK):
            chunk_np = feats_np[i:i+CHUNK]

            # skip chunks smaller than k (SUGAR requires >= k rows)
            if len(chunk_np) < 5:
                continue

            x = torch.as_tensor(chunk_np, dtype=torch.float32, device=DEVICE)

            with torch.inference_mode():
                z = ENCODER(x)  # shape (chunk_size, emb_dim)

            # SUGAR POOLER (CPU)
            z_cpu = z.cpu()

            # If z_cpu has fewer rows than k → skip
            if z_cpu.shape[0] < POOLER.k:
                continue

            pooled, _ = POOLER(z_cpu.unsqueeze(0))  # shape (1, emb_dim)
            vec = pooled[0].numpy()

            # Sanity check: must match EMB_DIM
            if vec.shape[0] != EMB_DIM:
                print(f"[WARN] {step.name} {ap_name}: pooled chunk wrong shape {vec.shape}")
                continue

            pooled_chunks.append(vec)

        # If *no valid chunks* → use zeros
        if len(pooled_chunks) == 0:
            result[ap_name] = np.zeros(EMB_DIM, dtype=np.float32)
            continue

        # Final AP embedding = mean over valid pooled chunks
        final_emb = np.mean(np.stack(pooled_chunks, axis=0), axis=0)
        result[ap_name] = final_emb.astype(np.float32)


    # Save result
    out_path = step / "embedding.npz"
    np.savez_compressed(out_path, **result)

    return f"[OK] {step.name}"

# ============================================================
# MAIN
# ============================================================
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--save_prefix", default="wifi_run")
    p.add_argument("--data", default="mywifi")
    p.add_argument("--emb_dim", type=int, default=20)
    p.add_argument("--device", default="cuda")
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()

    root = Path(args.root)
    step_folders = sorted(str(p) for p in root.glob("step_*") if p.is_dir())

    enc_path  = f"saved_models/{args.save_prefix}-{args.data}.pth"
    pool_path = f"saved_models/sugar-{args.save_prefix}-{args.data}.pth"

    print(f"[INFO] Found {len(step_folders)} step folders")
    print(f"[INFO] Encoder: {enc_path}")
    print(f"[INFO] Pooler : {pool_path}")
    print("[INFO] Starting multiprocessing...\n")

    with Pool(
        args.workers,
        initializer=worker_init,
        initargs=(enc_path, pool_path, args.data, args.emb_dim, args.device)
    ) as pool:
        for msg in pool.imap_unordered(process_step, step_folders):
            print(msg)

    print("\n[DONE] All embeddings generated.")


if __name__ == "__main__":
    main()
