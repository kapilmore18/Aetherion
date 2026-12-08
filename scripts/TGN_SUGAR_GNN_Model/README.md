#  TGN-MASTER  
Temporal Graph Networks + SUGAR Pooling for Wi-Fi Interference Representation Learning  
*(End-to-End Pipeline for Preprocessing → Training → Embedding Generation)*

---

##  Overview
This repository implements a complete representation-learning pipeline for network simulation logs using:

- **Temporal Graph Networks (TGN)** for event-level temporal embeddings  
- **AutoEncoder-based TGN compressor** for fixed-size latent vectors  
- **SUGAR (Subgraph Attention-based Pooler)** for per-AP state embeddings  
- **High-speed preprocessing & parquet conversion** for large NetSim logs  
- **Parallelized embedding generation** over thousands of simulation steps  

The pipeline consumes raw CSV logs from multiple simulation runs, merges them into a unified dataset, trains the GNN, and finally produces per-step AP embeddings usable for RL, analytics, or downstream ML tasks.

---

##  Repository Structure

```
tgn-master/
│
├── utils/
│   ├── preprocess_all_sims.py
│   ├── merge.py
│
├── modules/
│   ├── embedding_module.py
│   ├── sugar_model.py
│
├── run_full_pipeline.py
├── train_self_supervised.py
├── train_sugar.py
├── get_state_embedding.py
│
└── README.md
```

---

#  Quick Start

## 1️ Install Requirements
```
pip install -r requirements.txt
```

---

#  Preprocessing Simulation Logs

Convert multiple simulation runs (sim_xxxx folders) into TGN-ready parquet datasets.

### Command
```
python utils/preprocess_all_sims.py     --input_dir "PATH/TO/simulation_logs"     --dataset mywifi     --workers 8
```

This generates:
```
preprocess_temp/
    sim_00001/
    sim_00002/
    ...
```

(Optional) Merge into a unified dataset:
```
python utils/merge.py     --temp_root preprocess_temp     --dataset mywifi     --output_dir ./data
```

---

#  Training the Model (TGN + SUGAR)

Two training modes are provided:

---

##  Fast Training (Quick Test)
```
python run_full_pipeline.py     --dataset mywifi     --use_combined_dataset     --emb_dim 128     --tgn_epochs 15     --sugar_epochs 10     --k 5     --device cuda     --max_timesteps 50000
```

---

##  Full Training (High Accuracy)
```
python run_full_pipeline.py     --dataset mywifi     --use_combined_dataset     --emb_dim 128     --tgn_epochs 30     --sugar_epochs 20     --k 5     --device cuda     --max_timesteps 80000
```

### Training Output Files
```
saved_models/
    wifi_run-mywifi.pth              # Trained TGN encoder
    sugar-wifi_run-mywifi.pth        # Trained SUGAR pooler
    mywifi_norm.npz                  # Normalization statistics
```

---

#  Generating Embeddings (Per Simulation Step)

After training, generate AP-level embeddings for each timestep:

### Command
```
python get_state_embedding.py     --log_dir "PATH/TO/step_folders"     --data mywifi     --save_prefix wifi_run     --emb_dim 100     --device cuda     --max_timesteps 80000
```

### Expected folder structure:
```
step_000000/
    dataset.parquet
    id_map.json
```

### Output generated:
```
step_000000/
    embedding.npz
```

Each `.npz` file contains:
```
ACCESS_POINT_1  →  [embedding vector]
ACCESS_POINT_2  →  [embedding vector]
...
```

---

#  Downstream Applications

These embeddings can be used for:

- Reinforcement Learning state augmentation  
- Interference graph prediction  
- AP congestion forecasting  
- Clustering / anomaly detection  
- PCA/t-SNE visualization of network behavior  
- Dynamic AP control policies  
- Multi-agent RL  

---

#  Tips & Best Practices

- Use SSDs + 8–16 CPU cores for preprocessing.  
- Larger embedding dims (64–256) typically improve model quality.  
- Set `k=5` for stable SUGAR pooling.  
- Compare baseline RL vs RL+GNN for results.  
- Use CUDA for TGN training; CPU for large-scale SUGAR pooling.  

---

#  Citation
If used in research or competition submissions:

> This work uses Temporal Graph Networks and SUGAR pooling adapted for multi-AP Wi-Fi simulations.

---

#  Contributions
Open to issues and pull requests.

---

#  Contact
For queries or improvements, please create an issue in this repository.
