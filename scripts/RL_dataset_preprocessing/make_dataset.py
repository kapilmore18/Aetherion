from pathlib import Path
import numpy as np
import pandas as pd


def build_dataset_from_csvs_per_file(
    obs_dir: str,
    act_dir: str,
    rew_dir: str,
    output_path: str = "offline_dataset.npz",
) -> None:
    """
    For EACH CSV triplet (observation_spaceX, action_spaceX, reward_spaceX):

      - Create (obs, next_obs, action, reward) pairs within each file.
      - Drop the last row of obs/action/reward because it has no next state.
      - Concatenate all file-level datasets into one D4RL-style dataset.
    """

    obs_dir = Path(obs_dir)
    act_dir = Path(act_dir)
    rew_dir = Path(rew_dir)

    # Collect matching files (assumes filenames line up correctly)
    obs_files = sorted(obs_dir.glob("observation_space*.csv"))
    act_files = sorted(act_dir.glob("action_space*.csv"))
    rew_files = sorted(rew_dir.glob("reward_space*.csv"))

    if not obs_files or not act_files or not rew_files:
        raise FileNotFoundError("Missing one or more types of CSV files.")

    if not (len(obs_files) == len(act_files) == len(rew_files)):
        raise ValueError(
            f"File count mismatch: {len(obs_files)} obs, "
            f"{len(act_files)} actions, {len(rew_files)} rewards"
        )

    all_obs, all_next_obs, all_actions, all_rewards, all_terminals = [], [], [], [], []

    for i, (obs_path, act_path, rew_path) in enumerate(zip(obs_files, act_files, rew_files)):
        print(f"\nProcessing file set {i}: {obs_path.name}")

        obs_df = pd.read_csv(obs_path, header=None)
        act_df = pd.read_csv(act_path, header=None)
        rew_df = pd.read_csv(rew_path, header=None)

        if len(obs_df) < 2:
            print(f"  Skipped {obs_path.name}: too few rows.")
            continue

        print(f"len(obs_df) = {len(obs_df.columns)}, len(act_df) = {len(act_df)}, len(rew_df) = {len(rew_df)}")

        # Build (obs, next_obs) pairs within the file
        obs_arr = obs_df.iloc[:-1].to_numpy(np.float32)
        next_obs_arr = obs_df.iloc[1:].to_numpy(np.float32)

        # Drop last action/reward row to align with obs pairs
        act_arr = act_df.iloc[:-1].to_numpy(np.float32)
        rew_arr = rew_df.iloc[:-1].to_numpy(np.float32)

        # If reward has multiple columns, take the first
        if rew_arr.ndim > 1:
            rew_arr = rew_arr[:, 0]

        num_pairs = len(obs_arr)
        terminals = np.zeros(num_pairs, dtype=np.float32)
        terminals[-1] = 1.0  # mark episode end per file

        all_obs.append(obs_arr)
        all_next_obs.append(next_obs_arr)
        all_actions.append(act_arr)
        all_rewards.append(rew_arr)
        all_terminals.append(terminals)

    # Combine all file-level datasets
    observations = np.concatenate(all_obs)
    next_observations = np.concatenate(all_next_obs)
    actions = np.concatenate(all_actions)
    rewards = np.concatenate(all_rewards)
    terminals = np.concatenate(all_terminals)

    print("\nFinal dataset shapes:")
    print(f"  observations      {observations.shape}")
    print(f"  next_observations {next_observations.shape}")
    print(f"  actions           {actions.shape}")
    print(f"  rewards           {rewards.shape}")
    print(f"  terminals         {terminals.shape}")


    np.savez(
        output_path,
        observations=observations,
        next_observations=next_observations,
        actions=actions,
        rewards=rewards,
        terminals=terminals,
    )

    print(f"\n✅ Saved dataset to {Path(output_path).resolve()}")


if __name__ == "__main__":
    build_dataset_from_csvs_per_file(
        obs_dir="dataset",
        act_dir="dataset",
        rew_dir="dataset",
        output_path="offline_dataset.npz",
    )
