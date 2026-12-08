# 🚀 START HERE - Quick Launch Guide

## Complete Setup in 3 Minutes!

### Step 1: Backend Setup (Terminal 1)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install flask flask-cors pandas
python csv_simulator.py
```

**Expected Output:**
```
Starting CSV Simulator...
Loaded 20 rows from ../master_changes.csv
Added iteration 1 - 4 rows
Waiting 3.45 seconds...
```

✅ Keep this terminal running!

---

### Step 2: API Server (Terminal 2)

```bash
cd backend
source venv/bin/activate
python api_server.py
```

**Expected Output:**
```
Starting API Server on http://localhost:5001
 * Running on http://0.0.0.0:5001
```

✅ Keep this terminal running!

---

### Step 3: Frontend (Terminal 3)

```bash
npm run dev
```

**Expected Output:**
```
  VITE v7.2.2  ready in XXX ms
  ➜  Local:   http://localhost:5173/
```

✅ Keep this terminal running!

---

### Step 4: Open Browser

Go to: **http://localhost:5173**

---

## ✅ Verification

You should see:
- ✅ Sidebar on the left with "Home" and access points
- ✅ Dashboard with 6 stat cards
- ✅ Access points showing as "AP-1", "AP-2", etc.
- ✅ Click an AP to see real-time graphs
- ✅ Sun/Moon toggle in top-right for dark mode

---

## 🐛 Quick Fixes

**"Cannot connect to API"**
```bash
# Check API is running:
curl http://localhost:5001/api/health
# Should return: {"status":"healthy"}
```

**"No access points"**
- Wait 10 seconds for first iteration
- Check Terminal 1 shows "Added iteration..."

**Port in use**
```bash
# Kill processes on ports
lsof -i :5001  # API
lsof -i :5173  # Frontend
kill -9 <PID>
```

---

## 🎉 You're All Set!

The dashboard is now running with:
- Real-time data updates every 2 seconds
- 6 metric graphs per access point
- Smooth scrolling animations
- Full dark mode support

**Enjoy your RRM-Plus Dashboard!** 🚀

---

*Need more help? Check README.md for detailed documentation.*

