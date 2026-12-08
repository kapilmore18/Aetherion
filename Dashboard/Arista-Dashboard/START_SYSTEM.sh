#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}============================================================${NC}"
echo -e "${BLUE}🚀 Starting Real-Time Dashboard System${NC}"
echo -e "${BLUE}============================================================${NC}"
echo ""

# Function to check if a process is running on a port
check_port() {
    lsof -i :$1 >/dev/null 2>&1
    return $?
}

# Check if ports are available
echo -e "${YELLOW}🔍 Checking port availability...${NC}"

if check_port 5001; then
    echo -e "${RED}❌ Port 5001 is already in use (API Server)${NC}"
    echo -e "${YELLOW}   Kill the process with: lsof -ti:5001 | xargs kill -9${NC}"
    exit 1
fi

if check_port 5173; then
    echo -e "${RED}❌ Port 5173 is already in use (Frontend)${NC}"
    echo -e "${YELLOW}   Kill the process with: lsof -ti:5173 | xargs kill -9${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Ports 5001 and 5173 are available${NC}"
echo ""

# Create log directory
mkdir -p logs

echo -e "${BLUE}============================================================${NC}"
echo -e "${BLUE}📋 Starting Services...${NC}"
echo -e "${BLUE}============================================================${NC}"
echo ""

# Start Real-time Simulator
echo -e "${YELLOW}1️⃣  Starting Real-time Simulator...${NC}"
cd backend
source venv/bin/activate
nohup python realtime_simulator.py > ../logs/simulator.log 2>&1 &
SIMULATOR_PID=$!
echo -e "${GREEN}   ✅ Simulator started (PID: $SIMULATOR_PID)${NC}"
echo -e "${GREEN}      Log: logs/simulator.log${NC}"
cd ..
sleep 2

# Start API Server
echo -e "${YELLOW}2️⃣  Starting API Server...${NC}"
cd backend
source venv/bin/activate
nohup python api_server.py > ../logs/api.log 2>&1 &
API_PID=$!
echo -e "${GREEN}   ✅ API Server started (PID: $API_PID)${NC}"
echo -e "${GREEN}      Log: logs/api.log${NC}"
cd ..
sleep 2

# Start Frontend
echo -e "${YELLOW}3️⃣  Starting Frontend...${NC}"
nohup npm run dev > logs/frontend.log 2>&1 &
FRONTEND_PID=$!
echo -e "${GREEN}   ✅ Frontend started (PID: $FRONTEND_PID)${NC}"
echo -e "${GREEN}      Log: logs/frontend.log${NC}"
sleep 3

echo ""
echo -e "${BLUE}============================================================${NC}"
echo -e "${GREEN}✨ System Started Successfully!${NC}"
echo -e "${BLUE}============================================================${NC}"
echo ""
echo -e "${GREEN}🌐 Frontend:${NC}      http://localhost:5173"
echo -e "${GREEN}🔗 API Server:${NC}    http://localhost:5001"
echo ""
echo -e "${YELLOW}📊 Process IDs:${NC}"
echo -e "   Simulator: $SIMULATOR_PID"
echo -e "   API:       $API_PID"
echo -e "   Frontend:  $FRONTEND_PID"
echo ""
echo -e "${YELLOW}📁 Logs:${NC}"
echo -e "   tail -f logs/simulator.log"
echo -e "   tail -f logs/api.log"
echo -e "   tail -f logs/frontend.log"
echo ""
echo -e "${RED}🛑 To stop all services:${NC}"
echo -e "   ./STOP_SYSTEM.sh"
echo ""
echo -e "${BLUE}============================================================${NC}"

# Save PIDs to file for stop script
echo "$SIMULATOR_PID" > logs/pids.txt
echo "$API_PID" >> logs/pids.txt
echo "$FRONTEND_PID" >> logs/pids.txt

