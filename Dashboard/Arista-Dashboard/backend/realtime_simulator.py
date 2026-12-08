"""
Real-time CSV Simulator
Reads from master_changes.csv and progressively adds iterations to realtime_changes.csv
"""
import pandas as pd
import time
import random
import os
from pathlib import Path

# Paths
BACKEND_DIR = Path(__file__).parent
PROJECT_DIR = BACKEND_DIR.parent
MASTER_CSV = PROJECT_DIR / 'master_changes.csv'
REALTIME_CSV = PROJECT_DIR / 'realtime_changes.csv'

class RealtimeSimulator:
    def __init__(self):
        self.master_df = None
        self.current_iteration = 0
        self.total_iterations = 0
        self.num_access_points = 0
        self.running = False
        
    def load_master_csv(self):
        """Load the master CSV file"""
        print(f"📂 Loading master CSV from: {MASTER_CSV}")
        if not MASTER_CSV.exists():
            raise FileNotFoundError(f"Master CSV not found at: {MASTER_CSV}")
        
        self.master_df = pd.read_csv(MASTER_CSV)
        print(f"✅ Loaded {len(self.master_df)} rows from master CSV")
        
        # Detect iterations and access points
        self.total_iterations = self.master_df['iteration'].max()
        first_iteration_rows = self.master_df[self.master_df['iteration'] == 1]
        self.num_access_points = len(first_iteration_rows)
        
        print(f"📊 Total iterations: {self.total_iterations}")
        print(f"📡 Access points per iteration: {self.num_access_points}")
        
    def initialize_realtime_csv(self):
        """Create/reset the realtime CSV file with headers only"""
        print(f"🔄 Initializing realtime CSV at: {REALTIME_CSV}")
        
        # Write only headers
        headers_df = pd.DataFrame(columns=self.master_df.columns)
        headers_df.to_csv(REALTIME_CSV, index=False)
        
        print(f"✅ Realtime CSV initialized with headers")
        
    def add_next_iteration(self):
        """Add the next iteration to realtime_changes.csv"""
        self.current_iteration += 1
        
        if self.current_iteration > self.total_iterations:
            print(f"⚠️  Reached end of master CSV (iteration {self.total_iterations})")
            print(f"🔁 Restarting from iteration 1")
            self.current_iteration = 1
            self.initialize_realtime_csv()
        
        # Get rows for current iteration
        iteration_rows = self.master_df[
            self.master_df['iteration'] == self.current_iteration
        ].copy()
        
        if len(iteration_rows) == 0:
            print(f"⚠️  No data found for iteration {self.current_iteration}")
            return
        
        # Append to realtime CSV
        iteration_rows.to_csv(REALTIME_CSV, mode='a', header=False, index=False)
        
        print(f"✅ Added iteration {self.current_iteration} ({len(iteration_rows)} rows) to realtime CSV")
        
    def run(self):
        """Main loop to simulate real-time data"""
        print("\n" + "="*60)
        print("🚀 Starting Real-Time CSV Simulator")
        print("="*60 + "\n")
        
        self.load_master_csv()
        self.initialize_realtime_csv()
        self.running = True
        
        print("\n" + "="*60)
        print("⏰ Simulator running! Adding iterations every 2-5 seconds...")
        print("🛑 Press Ctrl+C to stop")
        print("="*60 + "\n")
        
        try:
            while self.running:
                # Add next iteration
                self.add_next_iteration()
                
                # Random delay between 2-5 seconds
                delay = random.uniform(2, 5)
                print(f"⏳ Waiting {delay:.1f} seconds before next iteration...\n")
                time.sleep(delay)
                
        except KeyboardInterrupt:
            print("\n" + "="*60)
            print("🛑 Simulator stopped by user")
            print("="*60)
            self.running = False

if __name__ == '__main__':
    simulator = RealtimeSimulator()
    simulator.run()

