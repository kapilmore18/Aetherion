MORL — Multi-Objective RL for NetSim
------------------------------------

Short description
Repository for training graph-based (GNN) policies to control NetSim access points across multiple objectives (throughput, latency, retry). Includes preprocessing, offline training from recorded data, and online training interacting with NetSim via a Gym wrapper.

Repository layout
- netsim_env_v2.py — Gym environment that wraps NetSimCore. Reads NetSim CSV logs from IOPATH/log and returns observations + multi-objective reward vectors.
- offline_train.py — Offline trainer (behavioral cloning + critic regression) for the heterogenous GNN actor-critic. Loads .pt datasets and writes .pth model checkpoints.
- online_train.py — Online PPO-style trainer using NetSimGlobalEnv for interaction and Weights & Biases logging.
- v3.py — NetSim CLI helpers (run_netsim_cli) and NetSimConfig wrapper.
- io_utils.py, helpers.py — I/O and utility helpers.
- state_space.py, supporting_metrics.py, throughput_metrics.py, retry_metrics.py — metric and state helper modules.
- preprocess/ — preprocessing scripts:
  - morl_preprocess.py
  - df_conbiner.py
- model_outputs/ — pretrained weights and offline datasets (.pth, .pt).
- wandb/ — archived W&B run data.

Requirements
- Python 3.8+
- numpy, pandas, torch, torch_geometric, gymnasium, wandb
- NetSimCore executable + valid license (required for online training)
- GPU strongly recommended

Installation example
python -m pip install numpy pandas torch torchvision torchaudio torch-geometric gymnasium wandb

Quick start
1) Prepare NetSim
Place NetSimCore.exe and license in a folder. Set APP_PATH, LICENSE_PATH, and IOPATH in online_train.py.

2) Preprocess logs (optional)
Use scripts in preprocess/ to combine logs and produce a .pt dataset.
Example:
python preprocess/morl_preprocess.py
python preprocess/df_conbiner.py

3) Offline training
Edit constants in offline_train.py:
- DATASET_PATH
- MODEL_SAVE_PATH
Run:
python offline_train.py

4) Online training
Edit constants in online_train.py:
- CONFIG_PATH, IOPATH, APP_PATH, LICENSE_PATH
- WANDB_PROJECT, WANDB_ENTITY (optional)
(Optional) add pretrained weights at offline_morl_weights.pth
Run:
python online_train.py

Environment, observations & rewards
- Observation format:
  [Num_APs * 12 features] + [Num_APs * Num_APs adjacency flattened]
- 12 features per AP include config, dynamic, and relative features.
- Reward is a multi-objective vector (throughput, latency, retry) per AP.

Model overview
- Heterogeneous GNN actor-critic (AP and client nodes).
- Actor outputs per-AP actions (power, channel) in [-1, 1].
- Three independent critics: throughput, latency, retry.
- offline_train.py performs supervised training.
- online_train.py performs PPO-style RL training with WandB logging.

Tips & gotchas
- Ensure NUM_APS and NUM_AP_FEATURES match dataset and environment.
- NetSim CSV columns may differ; adjust netsim_env_v2.py if needed.
- If PPO outputs fewer actions per AP, adjust num_actions accordingly.

Files to edit before running
- online_train.py — paths & WandB config
- offline_train.py — dataset path
- netsim_env_v2.py — channel sets, power limits, CSV field names

Useful commands
python offline_train.py
python online_train.py
python preprocess/morl_preprocess.py

Outputs
- Trained weights: model_outputs/*.pth
- Offline datasets: model_outputs/*.pt
- Training logs: output_logs/training_log_detailed.csv
- WandB runs in wandb/

Contributing
Submit issues or PRs with clear descriptions. Keep PRs focused on single features and include tests.

License & authors
Add a license file if open-sourcing.
Author: repository owner.
