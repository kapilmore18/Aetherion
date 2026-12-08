import subprocess
import os

def kill_zombies():
    print("\n=== ZOMBIE CLEANUP UTILITY (SURGICAL) ===")
    
    # 1. TARGETS: partial names of scripts we WANT to kill
    # Changed 'makeEnvwithInf' -> 'makeEnv' to catch ANY makeEnv version
    targets = ['MAB.py', 'cvaq.py', 'makeEnv'] 
    
    # 2. WHITELIST: partial names of scripts we MUST PROTECT
    whitelist = ['process_throughput.py', 'kill_zombies.py', 'ashi.py', 'extension']
    
    print("\nScanning Python and MATLAB processes...")
    killed_count = 0

    try:
        # Get command lines for both Python and MATLAB
        cmd = 'wmic process where "name=\'python.exe\' or name=\'matlab.exe\'" get commandline,processid'
        output = subprocess.check_output(cmd, shell=True).decode('utf-8', errors='ignore')
        lines = output.strip().split('\n')

        for line in lines:
            line = line.strip()
            if not line: continue
            
            # Extract PID (last element) and Command Line (everything else)
            parts = line.rsplit(None, 1)
            if len(parts) < 2: continue
            
            command_line = parts[0]
            pid = parts[1]
            
            # Normalization for matching
            cmd_lower = command_line.lower()
            
            # --- THE LOGIC ---
            is_target = any(t.lower() in cmd_lower for t in targets)
            is_whitelisted = any(w.lower() in cmd_lower for w in whitelist)
            
            if is_target and not is_whitelisted:
                print(f" -> Found Zombie: ...{command_line[-50:]} (PID: {pid})")
                try:
                    # /T kills child processes (crucial for MATLAB helpers)
                    subprocess.run(f"taskkill /F /PID {pid} /T", shell=True, 
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    print(f"    [KILLED]")
                    killed_count += 1
                except:
                    print(f"    [FAILED]")

    except Exception as e:
        print(f"Error scanning processes: {e}")

    if killed_count == 0:
        print("System is clean. No matching zombies found.")
    else:
        print(f"\nCleanup Complete. Removed {killed_count} zombies.")

if __name__ == "__main__":
    kill_zombies()