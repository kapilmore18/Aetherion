# Aetherion — Client-Aware AI RRM

**Arista Networks — Inter IIT Tech Meet 14.0** *(Oct 2025 – Dec 2025)*

A comprehensive framework for client-aware AI Radio Resource Management (RRM), combining Temporal Graph Networks, offline-to-online reinforcement learning, contextual bandits, and explainable controller logic.

## Key Highlights

- **Spatio-Temporal Graph Modeling:** Built a **Temporal Graph Network (TGN)** with self-supervised subgraph pooling (**SUGAR**) for spatio-temporal embeddings.
- **Offline-to-Online RL:** Developed an offline-to-online RL pipeline with **contextual bandits**, converging in **70% fewer steps** than offline RL.
- **Baseline Gains:** Achieved a **2× improvement** over Bayesian optimization baselines and **>20% improvement** across all performance metrics.
- **Multi-Objective RRM Controller:** Engineered a multi-objective RRM controller balancing throughput, latency, and fairness using learned network policies.

## Overview

This repository implements an end-to-end pipeline for intelligent network resource management, combining multiple machine learning paradigms to optimize wireless network performance. The system processes real-world telemetry data, trains sophisticated RL and GNN models, and provides interpretable insights through explainability modules.

## Architecture

The system is organized into specialized modules that handle different aspects of the ML pipeline:

```
├── Dashboard/                     # Visualization and monitoring interface
├── dataset/                       # Shared dataset repository
├── scripts/                       # Automation and pipeline utilities
├── policy_template.json          # RL policy configuration template
└── Report              # Specialized processing modules
```

## Core Modules

### Data Processing & Preparation

**Client_View_Telemetry_Preprocessing**
- Ingests and cleans raw network telemetry data
- Generates structured datasets for downstream models
- **Key Directories:**
  - `preprocessing_outputs/` - Processed telemetry outputs
  - `preprocessing_scripts/` - Data transformation pipelines

**RL_dataset_preprocessing**
- Prepares formatted datasets specifically for reinforcement learning
- **Key Directories:**
  - `data/` - Raw RL inputs
  - `dataset/` - Final preprocessed training data

### Machine Learning Models

**Multi_Objective_Reinforcement_Learning**
- Implements multi-objective RL algorithms for network optimization
- Balances competing objectives (throughput, latency, fairness)
- **Key Directories:**
  - `model_outputs/` - Trained policies and performance metrics
  - `preprocess/` - MORL-specific data preparation utilities

**RL_Methods_QL**
- Classical and modern Q-Learning implementations
- Baseline algorithms for performance comparison

**TGN_SUGAR_GNN_Model**
- Graph Neural Network architectures for temporal network modeling
- Combines Temporal Graph Networks (TGN) with spatial reasoning
- **Key Directories:**
  - `data/` - Graph-structured inputs
  - `model/` - Core GNN architectures
  - `modules/` - Reusable layer components
  - `RL_GNN/` - RL-GNN integration layer
  - `saved_checkpoints_cql/` - Conservative Q-Learning checkpoints
  - `saved_models/` - Trained model weights
  - `evaluation/` - Testing scripts and results
  - `log/` - Training progress logs
  - `tgn_output/` - TGN inference results
  - `utils/` - Helper functions

### Decision Making & Control

**Multi_Armed_Bandit**
- Contextual bandit algorithms for rapid policy adaptation
- Per-access-point decision optimization
- **Key Directories:**
  - `merged_outputs_per_AP/` - Aggregated rewards and policy logs

**RRM_controller**
- Radio Resource Management controller implementation
- Translates model outputs into network actions

### Analysis & Interpretability

**Explainability_model**
- Feature importance analysis
- SHAP and LIME explanations for model decisions
- Interpretability artifacts for debugging and validation

## Getting Started

### Prerequisites

```bash
python >= 3.8
pip >= 21.0
```

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd <repository-name>
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

### Quick Start

#### 1. Data Preprocessing

Process raw telemetry data:
```bash
python Client_View_Telemetry_Preprocessing/preprocessing_scripts/run_preprocessing.py
```

Prepare RL datasets:
```bash
python RL_dataset_preprocessing/prepare_data.py
```

#### 2. Model Training

Train Multi-Objective RL models:
```bash
python Multi_Objective_Reinforcement_Learning/train_morl.py
```

Train Temporal Graph Networks:
```bash
python TGN_SUGAR_GNN_Model/train_tgn.py
```

#### 3. Evaluation & Deployment

Run model evaluation:
```bash
python TGN_SUGAR_GNN_Model/evaluation/evaluate_model.py
```

Launch monitoring dashboard:
```bash
python Dashboard/app.py
```

## Configuration

Policy templates and hyperparameters can be customized through `policy_template.json`:

```json
{
  "learning_rate": 0.001,
  "discount_factor": 0.99,
  "exploration_rate": 0.1,
  ...
}
```

> ⚠️ **Important:** Do NOT open `policy_template.json` or any JSON configuration files in Excel. Excel automatically reformats numeric values, dates, and scientific notation, which will corrupt the configuration data. Always use a text editor (VS Code, Sublime, Notepad++, etc.) for editing JSON files.

## Project Roadmap

### In Progress
- [ ] Unified pipeline runner across all modules
- [ ] Dataset versioning and provenance tracking
- [ ] End-to-end RL-GNN orchestration framework

### Planned
- [ ] Production-ready controller deployment
- [ ] Real-time inference optimization
- [ ] Automated hyperparameter tuning
- [ ] Extended explainability dashboards

## Contributing

Contributions are welcome! Please ensure:
- Code follows existing style conventions
- New features include tests and documentation
- Preprocessing scripts are idempotent

## License

[Specify License]

## Contact

- **Kapil More** — `mkapil23@iitk.ac.in` • [GitHub](https://github.com/kapilmore18)

---

**Built with:** PyTorch • TensorFlow • Ray RLlib • DGL • NetworkX