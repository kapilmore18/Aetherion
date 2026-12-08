# ⚡ Quick Start Guide

## 🎯 One-Command Startup (Recommended)

```bash
./START_SYSTEM.sh
```

This automatically starts all three services:
1. Real-time Simulator (backend)
2. API Server (backend)
3. Frontend (React + Vite)

Then open: **http://localhost:5173**

## 🛑 Stop All Services

```bash
./STOP_SYSTEM.sh
```

---

## 📖 Manual Startup (3 Terminals)

If you prefer manual control, open 3 terminals:

### Terminal 1: Simulator
```bash
cd backend
source venv/bin/activate
python realtime_simulator.py
```

### Terminal 2: API Server
```bash
cd backend
source venv/bin/activate
python api_server.py
```

### Terminal 3: Frontend
```bash
npm run dev
```

---

## 🎮 What You'll See

### Backend Simulator Output
```
============================================================
🚀 Starting Real-Time CSV Simulator
============================================================

📂 Loading master CSV from: ../master_changes.csv
✅ Loaded 932 rows from master CSV
📊 Total iterations: 233
📡 Access points per iteration: 4

✅ Added iteration 1 (4 rows) to realtime CSV
⏳ Waiting 3.2 seconds before next iteration...
```

### Frontend Dashboard
- **Left Sidebar**: Shows 4 access points (AP-1, AP-2, AP-3, AP-4)
- **Home Page**: Dashboard overview with statistics
- **AP Pages**: Click any AP to see 6 real-time graphs
- **Graphs**: Start empty, fill from right (t=0) to left (t=60)

---

## 📊 Graph Behavior

**Timeline (X-axis):** `60s ← ← ← ← ← ← ← ← 0s` (reversed, like Task Manager)

**Progressive filling:**
```
After 1 iteration:  |                                     •
After 3 iterations: |                              •   •  •
After 10 iterations:|  •   •   •   •   •   •   •   •   •  •
                     60  54  48  42  36  30  24  18  12  6  0
```

---

## 🔍 Monitoring Logs

### View simulator log
```bash
tail -f logs/simulator.log
```

### View API log
```bash
tail -f logs/api.log
```

### View frontend log
```bash
tail -f logs/frontend.log
```

---

## ⚙️ System Requirements

### Backend
- Python 3.8+
- Virtual environment activated
- Dependencies: `Flask`, `pandas`, `Flask-CORS`

### Frontend
- Node.js 18+
- npm or yarn
- Dependencies: React, MUI, Recharts

---

## 🐛 Common Issues

### "Port already in use"
```bash
# Kill process on port 5001 (API)
lsof -ti:5001 | xargs kill -9

# Kill process on port 5173 (Frontend)
lsof -ti:5173 | xargs kill -9
```

### "realtime_changes.csv not found"
- Wait a few seconds after starting the simulator
- It creates the file automatically

### "No data in graphs"
- Check all 3 services are running
- Wait 5-10 seconds for data to accumulate
- Check browser console for errors

---

## 📁 File Structure

```
new dashboard/
├── START_SYSTEM.sh        ← Start all services
├── STOP_SYSTEM.sh         ← Stop all services
├── master_changes.csv     ← Original data (233 iterations)
├── realtime_changes.csv   ← Auto-generated (real-time)
├── backend/
│   ├── realtime_simulator.py  ← Adds iterations
│   ├── api_server.py           ← Serves data
│   └── requirements.txt
└── src/
    ├── components/
    │   ├── Sidebar.jsx         ← Navigation
    │   └── RealTimeGraph.jsx   ← Graph component
    └── pages/
        ├── Home.jsx            ← Dashboard home
        └── AccessPointDetail.jsx ← AP graphs
```

---

## 🎯 Key Features

✅ **Real-time updates** every 0.5 seconds  
✅ **Auto-scrolling graphs** (newest on right)  
✅ **Last 10 iterations** displayed (60 seconds)  
✅ **5 decimal precision** on all values  
✅ **Dark mode support** with theme toggle  
✅ **Responsive design** with glassmorphic UI  
✅ **4 access points** auto-detected from CSV  
✅ **6 metrics per AP** (throughput, retry rate, MCS, etc.)  

---

## 📚 Additional Documentation

- **REALTIME_SYSTEM_GUIDE.md** - Complete system architecture
- **backend/START_BACKEND.md** - Detailed backend guide
- **FEATURES.md** - Full feature list

---

**Ready to start? Run `./START_SYSTEM.sh` and open http://localhost:5173** 🚀

