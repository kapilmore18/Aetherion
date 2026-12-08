import os
import glob
from concurrent.futures import ProcessPoolExecutor
from tqdm import tqdm  # pip install tqdm
from preprocess_netsim_to_tgn import main  # Assuming your main processing logic is in preprocess.py

# ... (Keep your imports and your main(args) function definitions above this) ...

# 1. Create a class to mimic the argparse arguments
# Since we aren't using command line flags for every folder, we hardcode the defaults here.
class ProcessingArgs:
    def __init__(self, input_dir, out_dir):
        self.input_dir = input_dir
        self.out_dir = out_dir
        # Defaults defined in your original script
        self.time_window = 1.0
        self.output = "mywifi.parquet"
        self.radio = "radio.parquet"
        self.link = "link.parquet"
        self.buffer = "buffer.parquet"
        self.app = "app_flow.parquet"
        self.backoff = "backoff.parquet"

# 2. Define the worker function
def process_single_folder(folder_path):
    """
    This function runs on a single CPU core.
    It prepares the args and calls your main logic.
    """
    try:
        # We assume the output goes INSIDE the same step folder.
        # If you want it elsewhere, change out_dir below.
        args = ProcessingArgs(input_dir=folder_path, out_dir=folder_path)
        
        # Call your existing main function
        main(args)
        return None # Success
    except Exception as e:
        return f"Error processing {os.path.basename(folder_path)}: {str(e)}"

if __name__ == "__main__":
    ROOT_DIR = r"E:\RL_dataset_raw\Ashish_3620\steps"
    # ROOT_DIR=r"E:\RL_dataset_raw\hariharan_10000\datasets_continuous_steps\steps"
    
    NUM_CORES = min(8, os.cpu_count() - 4)
    
    print(f" Scanning directory: {ROOT_DIR}")
    
    search_pattern = os.path.join(ROOT_DIR, "step_*")
    all_folders = [f for f in glob.glob(search_pattern) if os.path.isdir(f)]
    
    all_folders.sort()
    print(f" Found {len(all_folders)} folders. Starting processing on {NUM_CORES} cores...")

    errors = []
    
    with ProcessPoolExecutor(max_workers=NUM_CORES) as executor:
        results = list(tqdm(executor.map(process_single_folder, all_folders), total=len(all_folders)))

    # 5. Report Results
    for res in results:
        if res is not None:
            errors.append(res)

    print("\n--- Processing Complete ---")
    if errors:
        print(f"Finished with {len(errors)} errors. First 5 errors:")
        for err in errors[:5]:
            print(err)
    else:
        print("All folders processed successfully!")