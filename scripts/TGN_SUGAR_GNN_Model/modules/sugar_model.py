# sugar_model.py
import torch
import torch.nn as nn
import torch.nn.functional as F

class SubgraphPooler(nn.Module):
    """
    Trainable SUGAR-style pooling.
    Input:
        H : (N, D) or (1, N, D)
    Output:
        pooled : (1, D)
        att    : (N,)
    """

    def __init__(self, emb_dim=100, k=3):
        super().__init__()
        self.emb_dim = emb_dim
        self.k = k

        # Scoring network : assigns 1 scalar importance per node/event
        self.scorer = nn.Sequential(
            nn.Linear(emb_dim, emb_dim),
            nn.ReLU(),
            nn.Linear(emb_dim, 1)
        )

    def forward(self, H):
        """
        H: (N, D) or (1, N, D)
        """

        # ----------------------------------
        # Normalize input shape
        # ----------------------------------
        if H.dim() == 3:
            # (1, N, D) → (N, D)
            H = H[0]

        # ----------------------------------
        # Compute importance scores
        # ----------------------------------
        scores = self.scorer(H).squeeze(-1)     # (N,)
        att = torch.softmax(scores, dim=0)      # normalize

        # ----------------------------------
        # Select top-k
        # ----------------------------------
        N = H.size(0)
        k = min(self.k, N)
        topk_idx = torch.topk(att, k=k, dim=0).indices   # (k,)

        # ----------------------------------
        # Pool the selected rows
        # ----------------------------------
        selected = H[topk_idx]       # (k, D)
        pooled = selected.mean(dim=0, keepdim=True)   # (1, D)

        return pooled, att
