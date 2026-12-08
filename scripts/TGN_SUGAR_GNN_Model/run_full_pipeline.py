
"""
 Full pipeline runner for TGN + SUGAR (Parquet Version)

 Supports:
   --use_combined_dataset
   --tgn_epochs
   --sugar_epochs
   --k
   --max_timesteps
   --device
   --emb_dim

 Pipeline:
   1) Preprocess logs → ml_<dataset>.parquet (unless skipped)
   2) Copy parquet + id_map into data/
   3) Train TGN (self-supervised autoencoder)
   4) Train SUGAR
   5) Extract final SUGAR pooled embeddings
"""

import argparse
import subprocess
from pathlib import Path
import shutil
import sys


# =====================================================================
# STEP 1 — RUN PREPROCESSING (unless skipped)
# =====================================================================
def run_preprocessing(args):
    print("\n==============================")
    print(" STEP 1 — PREPROCESSING LOGS ")
    print("==============================\n")

    preprocess_script = Path("utils/preprocess_all_sims.py")
    if not preprocess_script.exists():
        print("[ERROR] preprocess_all_sims.py not found!")
        sys.exit(1)

    cmd = [
        sys.executable, str(preprocess_script),
        "--input_dir", args.input_dir,
        "--dataset", args.dataset,
        "--workers", "6"
    ]

    print("[INFO] Running:", " ".join(cmd), "\n")
    subprocess.check_call(cmd)

    print("[INFO] Preprocessing DONE.\n")



# =====================================================================
# STEP 2 — COPY GENERATED PARQUET + ID MAP INTO data/
# =====================================================================
def copy_to_tgn(args):
    print("\n==============================")
    print(" STEP 2 — COPYING FOR TGN    ")
    print("==============================\n")

    src_pq = Path("data") / f"ml_{args.dataset}.parquet"
    src_idmap = Path("preprocess_temp") / "sim_0" / "id_map.json"
    # If ID map is not in sim_0, find newest
    if not src_idmap.exists():
        candidates = list(Path("preprocess_temp").glob("sim_*/id_map.json"))
        if len(candidates) > 0:
            src_idmap = candidates[0]

    if not src_pq.exists():
        print("[ERROR] Expected parquet not found:", src_pq)
        sys.exit(1)

    dst_dir = Path("data")
    dst_dir.mkdir(exist_ok=True)

    dst_pq = dst_dir / f"ml_{args.dataset}.parquet"
    dst_idmap = dst_dir / f"{args.dataset}_id_map.json"

    shutil.copy(src_pq, dst_pq)
    shutil.copy(src_idmap, dst_idmap)

    print("[INFO] Copied:")
    print("   →", dst_pq)
    print("   →", dst_idmap, "\n")



# =====================================================================
# STEP 3 — TRAIN TGN (Autoencoder)
# =====================================================================
def run_tgn_training(args):
    print("\n==============================")
    print(" STEP 3 — TRAIN TGN          ")
    print("==============================\n")

    cmd = [
    sys.executable,
    "train_self_supervised.py",
    "--data", args.dataset,
    "--save_prefix", args.save_prefix,
    "--n_epoch", str(args.tgn_epochs),
    "--device", args.device,
    "--embedding_dim", str(args.emb_dim)
]


    print("[INFO] Running:", " ".join(cmd), "\n")
    subprocess.check_call(cmd)

    print("[INFO] TGN training DONE.\n")



# =====================================================================
# STEP 4 — TRAIN SUGAR
# =====================================================================
def run_sugar_training(args):
    print("\n==============================")
    print(" STEP 4 — TRAIN SUGAR        ")
    print("==============================\n")

    cmd = [
        sys.executable, "train_sugar.py",
        "--data", args.dataset,
        "--save_prefix", args.save_prefix,
        "--emb_dim", str(args.emb_dim),
        "--k", str(args.k),
        "--epochs", str(args.sugar_epochs),
        "--batch", "16",
        "--device", args.device,
        "--max_timesteps", str(args.max_timesteps)
    ]

    print("[INFO] Running:", " ".join(cmd), "\n")
    subprocess.check_call(cmd)

    print("[INFO] SUGAR training DONE.\n")



# =====================================================================
# STEP 5 — EXTRACT FINAL SUGAR EMBEDDINGS
# =====================================================================
def run_sugar_extract(args):
    print("\n==============================")
    print(" STEP 5 — EXTRACT EMBEDDINGS ")
    print("==============================\n")

    cmd = [
        sys.executable, "extract_sugar_embeddings.py",
        "--data", args.dataset,
        "--save_prefix", args.save_prefix,
        "--emb_dim", str(args.emb_dim),
        "--k", str(args.k),
        "--device", args.device,
        "--max_timesteps", str(args.max_timesteps)
    ]

    print("[INFO] Running:", " ".join(cmd), "\n")
    subprocess.check_call(cmd)

    print("[INFO] SUGAR embedding extraction DONE.\n")



# =====================================================================
# MAIN
# =====================================================================
def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--dataset", required=True)
    parser.add_argument("--input_dir", required=False)
    parser.add_argument("--out_dir", default="tgn_output")

    parser.add_argument("--use_combined_dataset", action="store_true")

    parser.add_argument("--tgn_epochs", type=int, default=20)
    parser.add_argument("--sugar_epochs", type=int, default=5)
    parser.add_argument("--emb_dim", type=int, default=100)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--max_timesteps", type=int, default=500)

    parser.add_argument("--save_prefix", default="wifi_run")
    parser.add_argument("--device", default="cpu")

    args = parser.parse_args()

    # -----------------------------------------
    # If using combined dataset → skip step 1 & 2
    # -----------------------------------------
    if args.use_combined_dataset:
        print("\n[INFO] Using existing combined parquet dataset.")
        print("[INFO] Skipping preprocessing.\n")
    else:
        if not args.input_dir:
            print("[ERROR] --input_dir required unless --use_combined_dataset is given.")
            sys.exit(1)

        run_preprocessing(args)
        copy_to_tgn(args)

    # TGN + SUGAR pipeline
    run_tgn_training(args)
    run_sugar_training(args)
    run_sugar_extract(args)

    print("\n==============================")
    print(" FULL PIPELINE COMPLETED 🎉  ")
    print("==============================\n")


if __name__ == "__main__":
    main()
