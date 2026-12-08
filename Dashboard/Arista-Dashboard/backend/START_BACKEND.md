# 🚀 Backend Startup Guide

## Overview
The backend consists of two services that work together:
1. **Real-time Simulator** - Reads `master_changes.csv` and progressively adds iterations to `realtime_changes.csv`
2. **API Server** - Serves data from `realtime_changes.csv` to the frontend

## Prerequisites
```bash
# Make sure you're in the backend directory
cd backend

# Activate virtual environment (if not already activated)
source venv/bin/activate  # On macOS/Linux
# OR
venv\Scripts\activate     # On Windows

# Install dependencies (if not already installed)
pip install -r requirements.txt
```

## Starting the Services

### Terminal 1: Real-time Simulator
```bash
# Navigate to backend directory
cd backend

# Run the simulator
python realtime_simulator.py
```

**What it does:**
- Reads from `master_changes.csv` (233 iterations with 4 access points each)
- Creates/resets `realtime_changes.csv`
- Adds one complete iteration (4 rows) every 2-5 seconds
- Automatically detects number of access points
- Cycles back to iteration 1 when it reaches the end

**Output example:**
```
============================================================
🚀 Starting Real-Time CSV Simulator
============================================================

📂 Loading master CSV from: ../master_changes.csv
✅ Loaded 932 rows from master CSV
📊 Total iterations: 233
📡 Access points per iteration: 4
🔄 Initializing realtime CSV at: ../realtime_changes.csv
✅ Realtime CSV initialized with headers

============================================================
⏰ Simulator running! Adding iterations every 2-5 seconds...
🛑 Press Ctrl+C to stop
============================================================

✅ Added iteration 1 (4 rows) to realtime CSV
⏳ Waiting 3.2 seconds before next iteration...

✅ Added iteration 2 (4 rows) to realtime CSV
⏳ Waiting 4.7 seconds before next iteration...
```

### Terminal 2: API Server
```bash
# Navigate to backend directory (in a NEW terminal)
cd backend

# Activate virtual environment
source venv/bin/activate  # On macOS/Linux

# Run the API server
python api_server.py
```

**What it does:**
- Serves REST API on `http://localhost:5001`
- Reads from `realtime_changes.csv` (never touches `master_changes.csv`)
- Returns last 10 iterations for each access point
- Rounds values to 5 decimal places

**Output example:**
```
============================================================
🌐 Starting Flask API Server
============================================================
📂 Serving data from: ../realtime_changes.csv
🔗 API running at: http://localhost:5001
============================================================

 * Running on http://0.0.0.0:5001
```

## API Endpoints

### 1. Get Access Points
```bash
GET http://localhost:5001/api/access_points
```
Returns:
```json
{
  "access_points": ["ACCESS_POINT_1", "ACCESS_POINT_2", "ACCESS_POINT_3", "ACCESS_POINT_4"],
  "latest_iteration": 15,
  "total_rows": 60
}
```

### 2. Get AP Data
```bash
GET http://localhost:5001/api/ap/ACCESS_POINT_1
```
Returns:
```json
{
  "access_point": "ACCESS_POINT_1",
  "data": [
    {
      "iteration": 6,
      "median_downlink_throughput_edge": 0.29910,
      "p50_throughput": 0.29910,
      ...
    },
    ...
  ],
  "latest_iteration": 15,
  "iterations_count": 10
}
```

### 3. Health Check
```bash
GET http://localhost:5001/api/health
```

## How It Works

### Data Flow
```
master_changes.csv (233 iterations)
         ↓
realtime_simulator.py (adds 1 iteration every 2-5s)
         ↓
realtime_changes.csv (grows over time)
         ↓
api_server.py (serves last 10 iterations)
         ↓
Frontend (polls every 0.5s, displays graph)
```

### Graph Behavior
- **Start**: When only 1 iteration exists, graph shows 1 point at t=0
- **After 2 iterations**: Points at t=0 and t=6
- **After 3 iterations**: Points at t=0, t=6, t=12
- **After 10 iterations**: Full graph from t=0 to t=54
- **After 10+ iterations**: Always shows last 10, newest at t=0

### Time Mapping
```
Last iteration (newest)     → t=0  (rightmost)
2nd last iteration          → t=6
3rd last iteration          → t=12
4th last iteration          → t=18
5th last iteration          → t=24
6th last iteration          → t=30
7th last iteration          → t=36
8th last iteration          → t=42
9th last iteration          → t=48
10th last iteration (oldest)→ t=54 (leftmost)
```

## Stopping the Services

To stop either service:
1. Press `Ctrl+C` in the terminal
2. Wait for graceful shutdown

## Troubleshooting

### Simulator won't start
- ✅ Check that `master_changes.csv` exists in the project root
- ✅ Verify virtual environment is activated
- ✅ Check pandas is installed: `pip install pandas`

### API server won't start
- ✅ Check port 5001 is not in use: `lsof -i :5001`
- ✅ Verify Flask is installed: `pip install flask flask-cors`
- ✅ Make sure simulator has created `realtime_changes.csv`

### No data in frontend
- ✅ Check both services are running
- ✅ Verify `realtime_changes.csv` has data (wait a few seconds after starting simulator)
- ✅ Check browser console for API errors
- ✅ Test API manually: `curl http://localhost:5001/api/health`

## Notes
- The simulator automatically restarts from iteration 1 when it reaches iteration 233
- The API always serves the last 10 iterations, even if there are fewer
- Frontend polls every 0.5 seconds for smooth real-time updates
- All numeric values are rounded to 5 decimal places

