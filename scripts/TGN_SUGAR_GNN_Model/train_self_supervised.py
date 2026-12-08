

# import argparse
# import os
# from pathlib import Path
# import time
# import torch
# import torch.nn as nn
# import numpy as np

# from utils.data_processing import get_data

# # Simple autoencoder: encoder -> embedding_dim, decoder -> reconstruct input
# class AutoEncoder(nn.Module):
#     def __init__(self, input_dim, embedding_dim=100, hidden=128):
#         super(AutoEncoder, self).__init__()
#         self.encoder = nn.Sequential(
#             nn.Linear(input_dim, hidden),
#             nn.ReLU(),
#             nn.Linear(hidden, embedding_dim)
#         )
#         self.decoder = nn.Sequential(
#             nn.Linear(embedding_dim, hidden),
#             nn.ReLU(),
#             nn.Linear(hidden, input_dim)
#         )

#     def forward(self, x):
#         z = self.encoder(x)
#         recon = self.decoder(z)
#         return z, recon

# def train_epoch(model, optim, data, mask, device, batch_size=1024):
#     model.train()
#     total_loss = 0.0
#     indices = np.where(mask)[0]
#     np.random.shuffle(indices)
#     for start in range(0, len(indices), batch_size):
#         batch_idx = indices[start:start+batch_size]
#         batch_feats = torch.tensor(data[batch_idx], dtype=torch.float32, device=device)
#         z, recon = model(batch_feats)
#         loss = nn.functional.mse_loss(recon, batch_feats)
#         optim.zero_grad()
#         loss.backward()
#         optim.step()
#         total_loss += loss.item() * len(batch_idx)
#     return total_loss / max(1, len(indices))

# def main():
#     parser = argparse.ArgumentParser()
#     parser.add_argument('--data', type=str, default='mywifi', help='dataset name (ml_<data>.parquet)')
#     parser.add_argument('--n_epoch', type=int, default=10)
#     parser.add_argument('--batch', type=int, default=1024)
#     parser.add_argument('--embedding_dim', type=int, default=100)
#     parser.add_argument('--lr', type=float, default=1e-3)
#     parser.add_argument('--device', type=str, default='cpu')
#     parser.add_argument('--save_prefix', type=str, default='wifi_run')
#     args = parser.parse_args()

#     # load dataset
#     d = get_data(args.data)
#     features = d['features']            # shape (N, feature_dim)
#     feature_dim = int(d['feature_dim'])
#     train_mask = d['train_mask']
#     val_mask = d['val_mask']

#     # CLEAN NaNs / Infs
#     features = np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)

#     # =========================================================
#     # ★★★ FEATURE NORMALIZATION (CRITICAL) ★★★
#     # =========================================================
#     train_feats = features[train_mask]
#     mu = train_feats.mean(axis=0)
#     sigma = train_feats.std(axis=0)
#     sigma[sigma == 0] = 1.0

#     features = (features - mu) / sigma
#     features = features.astype(np.float32)

#     # save normalization (optional but recommended)
#     norm_path = Path("saved_models") / f"{args.data}_norm.npz"
#     os.makedirs("saved_models", exist_ok=True)
#     np.savez(norm_path, mu=mu, sigma=sigma)
#     print(f"[train] Normalization saved → {norm_path}")
#     # =========================================================

#     if args.device.startswith("cuda") and torch.cuda.is_available():
#         device = torch.device("cuda")
#     else:
#         device = torch.device("cpu")

#     print(f"[train] Using device: {device}")
#     print(f"[train] Events: {features.shape[0]}, feature_dim: {feature_dim}")

#     # model
#     model = AutoEncoder(input_dim=feature_dim, embedding_dim=args.embedding_dim).to(device)
#     optim = torch.optim.Adam(model.parameters(), lr=args.lr)

#     best_val_loss = float('inf')
#     save_dir = Path("saved_models")
#     save_dir.mkdir(exist_ok=True, parents=True)
#     model_path = save_dir / f"{args.save_prefix}-{args.data}.pth"

#     for epoch in range(1, args.n_epoch + 1):
#         start = time.time()
#         train_loss = train_epoch(model, optim, features, train_mask, device, batch_size=args.batch)

#         # ---------- CHUNKED VALIDATION (MEMMAP-SAFE) ----------
#         model.eval()
#         with torch.no_grad():
#             val_idx = np.where(val_mask)[0]
#             if len(val_idx) > 0:
#                 chunk = 20000
#                 total_loss = 0.0
#                 total_count = 0

#                 for start_i in range(0, len(val_idx), chunk):
#                     ids = val_idx[start_i:start_i + chunk]
#                     feats_val = torch.tensor(features[ids], dtype=torch.float32, device=device)
#                     _, recon_val = model(feats_val)
#                     loss = nn.functional.mse_loss(recon_val, feats_val, reduction='sum')
#                     total_loss += loss.item()
#                     total_count += len(ids)

#                 val_loss = total_loss / total_count
#             else:
#                 val_loss = 0.0
#         # -------------------------------------------------------

#         elapsed = time.time() - start
#         print(f"Epoch {epoch}/{args.n_epoch}  train_loss={train_loss:.6f}  val_loss={val_loss:.6f}  time={elapsed:.1f}s")

#         # save best
#         if val_loss < best_val_loss:
#             best_val_loss = val_loss
#             torch.save(model.state_dict(), model_path)
#             print(f"[train] Saved best model -> {model_path}")

#     print("[train] Training completed. Best val loss:", best_val_loss)
#     print("[train] Model saved at:", model_path)

# if __name__ == "__main__":
#     main()


import argparse
import os
from pathlib import Path
import time
import torch
import torch.nn as nn
import numpy as np

from utils.data_processing import get_data

# Simple autoencoder: encoder -> embedding_dim, decoder -> reconstruct input
class AutoEncoder(nn.Module):
    def __init__(self, input_dim, embedding_dim=100, hidden=128):
        super(AutoEncoder, self).__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, embedding_dim)
        )
        self.decoder = nn.Sequential(
            nn.Linear(embedding_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, input_dim)
        )

    def forward(self, x):
        z = self.encoder(x)
        recon = self.decoder(z)
        return z, recon

def train_epoch(model, optim, data, mask, device, batch_size=1024):
    model.train()
    total_loss = 0.0
    indices = np.where(mask)[0]
    np.random.shuffle(indices)
    for start in range(0, len(indices), batch_size):
        batch_idx = indices[start:start+batch_size]
        batch_feats = torch.tensor(data[batch_idx], dtype=torch.float32, device=device)
        z, recon = model(batch_feats)
        loss = nn.functional.mse_loss(recon, batch_feats)
        optim.zero_grad()
        loss.backward()
        optim.step()
        total_loss += loss.item() * len(batch_idx)
    return total_loss / max(1, len(indices))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=str, default='mywifi', help='dataset name (ml_<data>.parquet)')
    parser.add_argument('--n_epoch', type=int, default=10)
    parser.add_argument('--batch', type=int, default=1024)
    parser.add_argument('--embedding_dim', type=int, default=100)
    parser.add_argument('--lr', type=float, default=1e-3)
    parser.add_argument('--device', type=str, default='cpu')
    parser.add_argument('--save_prefix', type=str, default='wifi_run')
    args = parser.parse_args()

    # load dataset
    d = get_data(args.data)
    features = d['features']            # shape (N, feature_dim)
    feature_dim = int(d['feature_dim'])
    train_mask = d['train_mask']
    val_mask = d['val_mask']

    # CLEAN NaNs / Infs
    features = np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)

    # =========================================================
    # ★★★ FEATURE NORMALIZATION (CRITICAL) ★★★
    # =========================================================
    train_feats = features[train_mask]
    mu = train_feats.mean(axis=0)
    sigma = train_feats.std(axis=0)
    sigma[sigma == 0] = 1.0

    features = (features - mu) / sigma
    features = features.astype(np.float32)

    # save normalization (optional but recommended)
    norm_path = Path("saved_models") / f"{args.data}_norm.npz"
    os.makedirs("saved_models", exist_ok=True)
    np.savez(norm_path, mu=mu, sigma=sigma)
    print(f"[train] Normalization saved → {norm_path}")
    # =========================================================

    if args.device.startswith("cuda") and torch.cuda.is_available():
        device = torch.device("cuda")
    else:
        device = torch.device("cpu")

    print(f"[train] Using device: {device}")
    print(f"[train] Events: {features.shape[0]}, feature_dim: {feature_dim}")

    # model
    model = AutoEncoder(input_dim=feature_dim, embedding_dim=args.embedding_dim).to(device)
    optim = torch.optim.Adam(model.parameters(), lr=args.lr)

    best_val_loss = float('inf')
    save_dir = Path("saved_models")
    save_dir.mkdir(exist_ok=True, parents=True)
    model_path = save_dir / f"{args.save_prefix}-{args.data}.pth"

    for epoch in range(1, args.n_epoch + 1):
        start = time.time()
        train_loss = train_epoch(model, optim, features, train_mask, device, batch_size=args.batch)

        # ---------- CHUNKED VALIDATION (MEMMAP-SAFE) ----------
        model.eval()
        with torch.no_grad():
            val_idx = np.where(val_mask)[0]
            if len(val_idx) > 0:
                chunk = 20000
                total_loss = 0.0
                total_count = 0

                for start_i in range(0, len(val_idx), chunk):
                    ids = val_idx[start_i:start_i + chunk]
                    feats_val = torch.tensor(features[ids], dtype=torch.float32, device=device)
                    _, recon_val = model(feats_val)
                    loss = nn.functional.mse_loss(recon_val, feats_val, reduction='sum')
                    total_loss += loss.item()
                    total_count += len(ids)

                val_loss = total_loss / total_count
            else:
                val_loss = 0.0
        # -------------------------------------------------------

        elapsed = time.time() - start
        print(f"Epoch {epoch}/{args.n_epoch}  train_loss={train_loss:.6f}  val_loss={val_loss:.6f}  time={elapsed:.1f}s")

        # save best
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            torch.save(model.state_dict(), model_path)
            print(f"[train] Saved best model -> {model_path}")

    print("[train] Training completed. Best val loss:", best_val_loss)
    print("[train] Model saved at:", model_path)

if __name__ == "__main__":
    main()
