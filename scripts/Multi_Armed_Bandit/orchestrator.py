import subprocess
import time
import sys
import os
from kill_zombies import kill_zombies

# --- CONFIGURATION ---

# The script you want to run sequentially
SCRIPT_TO_RUN = 'run_all.py'

# How many times to run it
NUM_RUNS = 1000

# How long to wait (in seconds) between runs
DELAY_BETWEEN_RUNS = 1

# ---------------------

def main():
    """
    Runs the SCRIPT_TO_RUN multiple times, one after the other.
    """
    print(f"--- Starting sequential runner ---")
    print(f"Target script: {SCRIPT_TO_RUN}")
    print(f"Total runs: {NUM_RUNS}")
    print(f"Delay between runs: {DELAY_BETWEEN_RUNS} seconds")
    
    if not os.path.exists(SCRIPT_TO_RUN):
        print(f"\nError: Cannot find target script '{SCRIPT_TO_RUN}'.")
        print("Please make sure the filename is correct and it's in the same directory.")
        return

    python_executable = sys.executable
    
    try:
        for i in range(NUM_RUNS):
            print("\n" + "="*60)
            print(f"--- Starting run {i+1} of {NUM_RUNS} ---")
            print("="*60 + "\n")
            
            try:
                # Run run_all.py and wait for it to finish
                process = subprocess.run(
                    [python_executable, SCRIPT_TO_RUN],
                    check=True, 
                    text=True, 
                    stdout=sys.stdout,
                    stderr=sys.stderr
                )
                
                print(f"\n--- Run {i+1} completed successfully (Exit Code: {process.returncode}). ---")
                
            except subprocess.CalledProcessError as e:
                print(f"\n--- Run {i+1} FAILED (Exit Code: {e.returncode}). ---")
                print("Stopping sequential runner due to error.")
                kill_zombies() # Ensure zombies are dead
                break
            
            # Sleep Logic
            if i < NUM_RUNS - 1:
                print(f"\nWaiting for {DELAY_BETWEEN_RUNS} seconds...")
                time.sleep(DELAY_BETWEEN_RUNS)
                
    except KeyboardInterrupt:
        # This block catches Ctrl+C
        print("\n\n!!! User pressed Ctrl+C in ashu. Shutting down... !!!")
        kill_zombies() # KILL ZOMBIES HERE
        
    except Exception as e:
        print(f"\nAn unexpected error occurred during run: {e}")
        kill_zombies() # KILL ZOMBIES HERE

    print("\n" + "="*60)
    print("--- Sequential runner has finished. ---")
    print("="*60)

if __name__ == "__main__":
    main()