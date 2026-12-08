import subprocess
import os
import time
import sys
import signal  

# ============================================================
# CONFIGURATION
# ============================================================

# --- 1. SCRIPT NAMES ---
# <<< EDIT THIS TO MATCH YOUR .m FILE >>>
MATLAB_SCRIPT_NAME = 'makeEnvwithInf.m' 

MERGER_SCRIPT_NAME = 'cvaq.py'
UCB_SCRIPT_NAME = 'MAB.py'

# --- 2. LOG FILE NAMES (for output) ---
MATLAB_LOG_FILE = 'matlab.log'
MERGER_LOG_FILE = 'merger.log'
UCB_LOG_FILE = 'ucb.log'

# --- 3. TRIGGER FILE ---
# (Must match the OUTPUT_FILE in ucb_watcher.py)
TRIGGER_FILE_NAME = 'ucb_channel_selection_log_realtime.csv'

# ============================================================
# SCRIPT LAUNCHER AND MONITOR
# ============================================================

def run_and_monitor():
    """
    Launches all scripts and monitors for the trigger file.
    """
    
    # --- Check for script files ---
    scripts_to_check = [MERGER_SCRIPT_NAME, UCB_SCRIPT_NAME, MATLAB_SCRIPT_NAME]
    for script in scripts_to_check:
        if not os.path.exists(script):
            print(f"Error: Cannot find '{script}'. Please make sure it's in the same directory.")
            return

    # --- Clean up old trigger file ---
    if os.path.exists(TRIGGER_FILE_NAME):
        print(f"Cleaning up old trigger file: '{TRIGGER_FILE_NAME}'")
        try:
            os.remove(TRIGGER_FILE_NAME)
        except PermissionError:
            print(f"Warning: Could not remove '{TRIGGER_FILE_NAME}'. File might be in use.")
            print("Will proceed anyway...")

    # --- Process and log file handles ---
    merger_process = None
    ucb_process = None
    matlab_process = None
    
    merger_log = None
    ucb_log = None
    matlab_log = None

    try:
        # --- 1. Open Log Files ---
        print("Opening log files...")
        # Use sys.executable to ensure we're using the same python
        python_executable = sys.executable 
        
        merger_log = open(MERGER_LOG_FILE, 'w')
        ucb_log = open(UCB_LOG_FILE, 'w')
        matlab_log = open(MATLAB_LOG_FILE, 'w')

        # --- 2. Start the processes ---
        
        # Start Merger Script
        print(f"Starting {MERGER_SCRIPT_NAME} (output to {MERGER_LOG_FILE})...")
        merger_process = subprocess.Popen(
            [python_executable, '-u', MERGER_SCRIPT_NAME], 
            stdout=merger_log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )

        # Start UCB Script
        print(f"Starting {UCB_SCRIPT_NAME} (output to {UCB_LOG_FILE})...")
        ucb_process = subprocess.Popen(
            [python_executable, '-u', UCB_SCRIPT_NAME], 
            stdout=ucb_log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )

        # --- Start MATLAB Script ---
        # <-- MODIFIED SECTION to launch MATLAB in a new process group -->
        print(f"Starting MATLAB: {MATLAB_SCRIPT_NAME} (output to {MATLAB_LOG_FILE})...")
        matlab_cmd = ['matlab', '-nodesktop', '-nosplash', '-batch', f"run('{MATLAB_SCRIPT_NAME}')"]
        
        if os.name == 'nt':
            # On Windows, create a new process group that we can kill later
            creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
            start_new_session = False
        else:
            # On Linux/macOS, start a new session
            creation_flags = 0
            start_new_session = True

        matlab_process = subprocess.Popen(
            matlab_cmd, 
            stdout=matlab_log, stderr=subprocess.STDOUT,
            creationflags=creation_flags,
            start_new_session=start_new_session # Key for killing process group
        )
        # <-- END OF MODIFIED SECTION -->

        print(f"\nAll scripts are running. Monitoring for '{TRIGGER_FILE_NAME}'...")
        print("To view live output, run e.g.:")
        if os.name == 'nt':
            print(f"  Get-Content -Path .\\{UCB_LOG_FILE} -Wait (in PowerShell)")
        else:
            print(f"  tail -f {UCB_LOG_FILE}")
        print("Press Ctrl+C to stop all scripts manually at any time.")

        # --- 3. Monitor loop ---
        while True:
            # Check if the trigger file exists AND has content
            if os.path.exists(TRIGGER_FILE_NAME) and os.path.getsize(TRIGGER_FILE_NAME) > 0:
                print(f"\n--- Trigger file '{TRIGGER_FILE_NAME}' detected with content! ---")
                print("Shutdown signal received. Stopping all processes...")
                break # Exit the loop to go to the 'finally' block

            # --- Health Check ---
            if merger_process.poll() is not None:
                print(f"\nError: {MERGER_SCRIPT_NAME} terminated unexpectedly. Check {MERGER_LOG_FILE}. Stopping.")
                break
            if ucb_process.poll() is not None:
                print(f"\nError: {UCB_SCRIPT_NAME} terminated unexpectedly. Check {UCB_LOG_FILE}. Stopping.")
                break
            if matlab_process and matlab_process.poll() is not None:
                print(f"\nNotice: MATLAB script finished. Check {MATLAB_LOG_FILE}.")
                print("Monitoring python scripts to continue...")
                matlab_process = None # Set to None so we don't try to kill it
            
            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nUser pressed Ctrl+C. Stopping all processes...")
    except FileNotFoundError as e:
        if "matlab" in str(e).lower():
            print("\n--- ERROR ---")
            print("Could not find 'matlab' command.")
            print("Please ensure MATLAB is installed and added to your system's PATH.")
        else:
            print(f"\nAn unexpected FileNotFoundError occurred: {e}")
    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")

    finally:
        # --- 4. Shutdown sequence ---
        print("\n--- Sending termination signal ---")
        
        # <-- MODIFIED SECTION to kill the entire MATLAB process tree -->
        if matlab_process:
            print(f"Stopping MATLAB process tree (PID: {matlab_process.pid})...")
            try:
                if os.name == 'nt':
                    # On Windows, kill the entire process group forcefully
                    # /T kills child processes, /F forces it
                    subprocess.run(
                        ['taskkill', '/F', '/T', '/PID', str(matlab_process.pid)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )
                else:
                    # On Linux/macOS, kill the process group
                    os.killpg(os.getpgid(matlab_process.pid), signal.SIGKILL)
                print(f"Stopped MATLAB (PID: {matlab_process.pid})")
            except Exception as e:
                print(f"Warning: Could not forcefully kill MATLAB process. It may still be running. Error: {e}")
        # <-- END OF MODIFIED SECTION -->
            
        if ucb_process:
            ucb_process.terminate()
            print(f"Stopped {UCB_SCRIPT_NAME} (PID: {ucb_process.pid})")
            
        if merger_process:
            merger_process.terminate()
            print(f"Stopped {MERGER_SCRIPT_NAME} (PID: {merger_process.pid})")
            
        # --- 5. Close log files ---
        if merger_log: merger_log.close()
        if ucb_log: ucb_log.close()
        if matlab_log: matlab_log.close()
            
        print("All processes stopped and logs closed.")

if __name__ == "__main__":
    run_and_monitor()
