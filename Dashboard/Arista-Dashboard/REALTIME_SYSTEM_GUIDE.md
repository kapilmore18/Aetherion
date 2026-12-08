# 🎯 Real-Time Dashboard System - Complete Guide

## 📊 System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     MASTER DATA (Static)                        │
│                   master_changes.csv                            │
│              (233 iterations, 4 APs each)                       │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│                  REAL-TIME SIMULATOR                            │
│              realtime_simulator.py                              │
│    • Adds 1 iteration (4 rows) every 2-5 seconds               │
│    • Auto-detects number of access points                       │
│    • Cycles when reaching end                                   │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│                   REALTIME DATA (Growing)                       │
│                 realtime_changes.csv                            │
│           (Progressively updated every 2-5s)                    │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ↓
┌─────────────────────────────────────────────────────────────────┐
│                      API SERVER                                 │
│                   api_server.py                                 │
│    • Serves last 10 iterations per AP                          │
│    • Rounds values to 5 decimal places                         │
│    • Port: 5001                                                │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ↓ (HTTP REST API, polled every 0.5s)
┌─────────────────────────────────────────────────────────────────┐
│                    FRONTEND (React)                             │
│    • Polls every 0.5 seconds                                   │
│    • Displays last 10 iterations                               │
│    • X-axis: 60 to 0 seconds (reversed)                       │
│    • Newest data at t=0 (right side)                           │
│    • Port: 5173 (Vite dev server)                             │
└─────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start (3 Terminals Required)

### Terminal 1: Backend Simulator
```bash
cd "new dashboard/backend"
source venv/bin/activate
python realtime_simulator.py
```

### Terminal 2: API Server
```bash
cd "new dashboard/backend"
source venv/bin/activate
python api_server.py
```

### Terminal 3: Frontend
```bash
cd "new dashboard"
npm run dev
```

Then open: **http://localhost:5173**

## 📈 Graph Behavior Explained

### Time Mapping (Right to Left)
The X-axis shows time from **60 to 0 seconds**, with newest data on the **right** (like Windows Task Manager):

```
60s ←─────────────────────────→ 0s
 │                              │
Old                           New
(left)                      (right)
```

### Progressive Loading
When the system starts, the graph fills from **right to left**:

**After 1 iteration:**
```
60  54  48  42  36  30  24  18  12  6   0
                                     •  ← Only 1 point at t=0
```

**After 3 iterations:**
```
60  54  48  42  36  30  24  18  12  6   0
                             •   •   •  ← Points at t=12, 6, 0
```

**After 10 iterations (full graph):**
```
60  54  48  42  36  30  24  18  12  6   0
 •   •   •   •   •   •   •   •   •   •  ← All 10 points visible
```

### Time-Iteration Mapping
| Position | Time | Iteration |
|----------|------|-----------|
| Rightmost | t=0 | Latest (newest) |
| | t=6 | 2nd last |
| | t=12 | 3rd last |
| | t=18 | 4th last |
| | t=24 | 5th last |
| | t=30 | 6th last |
| | t=36 | 7th last |
| | t=42 | 8th last |
| | t=48 | 9th last |
| Leftmost | t=54 | 10th last (oldest) |

## 📋 Data Format

### master_changes.csv
Original data file with all 233 iterations:
```csv
timestamp,iteration,num_applications,AP,tx_power,chan_width,...
1763200804,1,3,ACCESS_POINT_1,38,20,...
1763200804,1,3,ACCESS_POINT_2,74,40,...
1763200804,1,3,ACCESS_POINT_3,41,40,...
1763200804,1,3,ACCESS_POINT_4,41,40,...
1763200833,2,3,ACCESS_POINT_1,41,40,...
...
```

### realtime_changes.csv
Dynamically updated file (starts empty):
- Same structure as master_changes.csv
- Grows by 4 rows (1 iteration) every 2-5 seconds
- Reset and starts over when reaching iteration 233

## 🎯 Key Metrics Displayed

Each access point displays 6 graphs:
1. **Median Downlink Throughput Edge** (Mbps)
2. **P50 Throughput** (Mbps)
3. **P95 Retry Rate** (%)
4. **Uplink PER P95** (%)
5. **Uplink MCS P50** (MCS)
6. **Downlink MCS P50** (MCS)

All values rounded to **5 decimal places**.

## 🔄 Update Frequencies

| Component | Update Interval | Purpose |
|-----------|----------------|---------|
| **Realtime Simulator** | 2-5 seconds (random) | Add new iteration |
| **Frontend Polling** | 0.5 seconds | Fetch latest data |
| **Graph Updates** | 0.5 seconds | Smooth animation |

## 🛠️ API Endpoints

### GET /api/access_points
Returns list of access points and latest iteration:
```json
{
  "access_points": ["ACCESS_POINT_1", "ACCESS_POINT_2", ...],
  "latest_iteration": 42,
  "total_rows": 168
}
```

### GET /api/ap/{ap_name}
Returns last 10 iterations for specific AP:
```json
{
  "access_point": "ACCESS_POINT_1",
  "data": [
    {
      "iteration": 33,
      "median_downlink_throughput_edge": 0.29910,
      "p50_throughput": 0.29910,
      ...
    },
    ...
  ],
  "latest_iteration": 42,
  "iterations_count": 10
}
```

### GET /api/health
Health check and system status.

## 📱 Frontend Features

### Sidebar
- **Home**: Dashboard overview
- **Access Points**: Dynamic list (updates every 0.5s)
- **Theme Toggle**: Light/Dark mode switch
- **Live Indicator**: Shows iteration count

### Graph Features
- **Real-time scrolling**: New data appears at t=0
- **Auto-scaling Y-axis**: Adjusts to data range with 10% padding
- **Smooth area fill**: Light gradient under the line
- **Hover tooltips**: Shows exact values and iteration info
- **Statistics panel**: Current value, average, range

## ⚠️ Important Notes

1. **Never modify master_changes.csv** during runtime
2. **Always start simulator before API server**
3. **realtime_changes.csv is auto-generated** (don't edit manually)
4. **Frontend reads only from realtime_changes.csv** via API
5. **System auto-restarts** from iteration 1 after 233

## 🐛 Troubleshooting

### Graph shows no data
- ✅ Check simulator is running and adding iterations
- ✅ Verify realtime_changes.csv exists and has data
- ✅ Check API server is running on port 5001
- ✅ Open browser console for errors

### Graph not updating
- ✅ Check frontend is polling (see Network tab)
- ✅ Verify simulator is adding new iterations
- ✅ Try refreshing the page

### Values look wrong
- ✅ All values should have max 5 decimal places
- ✅ Check API response format
- ✅ Verify correct metric is selected

## 🎨 Graph Styling

The graphs use:
- **Straight lines** (not curves) between points
- **Light filled area** underneath
- **Task Manager aesthetic** (reversed X-axis, right-to-left)
- **Glassmorphic cards** with backdrop blur
- **Dark mode support** with smooth transitions

## 📊 System Performance

- **Memory**: ~50MB for simulator + API server
- **CPU**: Minimal (< 1% average)
- **Network**: ~1KB per API call
- **Frontend updates**: Smooth 60fps animation
- **Total data transfer**: ~2KB/second during active use

## 🔐 Production Notes

For production deployment:
1. Use environment variables for paths
2. Add authentication to API endpoints
3. Use production WSGI server (gunicorn/uwsgi)
4. Add rate limiting
5. Set up proper logging
6. Use database instead of CSV for better performance

---

**Built with ❤️ for Inter IIT Tech Meet 14.0**

