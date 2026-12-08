# Used by extract_embeddings.py
import torch
import torch.nn as nn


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


@torch.no_grad()
def load_embedding_model(checkpoint_path, input_dim, embedding_dim, device="cpu"):
    """
    Always returns a callable encoder_fn(np_array) → numpy embeddings.
    """

    device = torch.device(device)

    # Build AE
    ae = AutoEncoder(input_dim=input_dim,
                     embedding_dim=embedding_dim,
                     hidden=128).to(device)

    state = torch.load(checkpoint_path, map_location=device)

    # ---- FIX: handle both pure-state and ('model', ...) checkpoints ----
    if isinstance(state, dict) and any(k.startswith("encoder") for k in state.keys()):
        # normal autoencoder state_dict
        ae.load_state_dict(state)
    elif isinstance(state, dict) and "model_state_dict" in state:
        ae.load_state_dict(state["model_state_dict"])
    elif isinstance(state, tuple):
        # some wrong save format (model, extra)
        state = state[0]
        if isinstance(state, dict):
            ae.load_state_dict(state)
        else:
            raise RuntimeError("Bad checkpoint format (tuple).")
    else:
        ae.load_state_dict(state)

    ae.eval()

    encoder = ae.encoder  # this is a torch.nn.Sequential

    # ---- always return a callable encoder_fn ----
    def encoder_fn(np_array):
        """
        np_array: (N, input_dim)
        returns:  (N, embedding_dim) numpy
        """
        x = torch.as_tensor(np_array, dtype=torch.float32, device=device)
        z = encoder(x)
        return z.detach().cpu().numpy()

    return encoder_fn

def load_autoencoder_full(checkpoint_path, input_dim, embedding_dim, device="cpu"):
    """
    Loads full AutoEncoder (encoder + decoder) as a torch.nn.Module 
    so SUGAR can call encoder_module.to(device).
    """
    device = torch.device(device if torch.cuda.is_available() else "cpu")

    model = AutoEncoder(
        input_dim=input_dim,
        embedding_dim=embedding_dim,
        hidden=128
    )
    model.load_state_dict(torch.load(checkpoint_path, map_location=device))
    model = model.to(device)
    model.eval()
    return model
