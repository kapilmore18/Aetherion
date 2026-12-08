import torch

d1 = torch.load(r"pathhh.pt")
d2 = torch.load(r"pathtt.pt")

combined = {}

for key in d1:
    v1 = d1[key]
    v2 = d2[key]

    if isinstance(v1, list):
        combined[key] = v1 + v2      # list concatenate
    elif torch.is_tensor(v1):
        combined[key] = torch.cat([v1, v2], dim=0)   # tensor concatenate
    else:
        raise TypeError(f"Unsupported type for key {key}")

torch.save(combined, "morl_offline_dataset.pt")