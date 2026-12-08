#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${RED}============================================================${NC}"
echo -e "${RED}🛑 Stopping Real-Time Dashboard System${NC}"
echo -e "${RED}============================================================${NC}"
echo ""

# Check if PIDs file exists
if [ ! -f "logs/pids.txt" ]; then
    echo -e "${YELLOW}⚠️  No PID file found. Killing by port...${NC}"
    
    # Kill by port
    if lsof -ti:5001 >/dev/null 2>&1; then
        echo -e "${YELLOW}   Killing API Server (port 5001)...${NC}"
        lsof -ti:5001 | xargs kill -9 2>/dev/null
        echo -e "${GREEN}   ✅ API Server stopped${NC}"
    fi
    
    if lsof -ti:5173 >/dev/null 2>&1; then
        echo -e "${YELLOW}   Killing Frontend (port 5173)...${NC}"
        lsof -ti:5173 | xargs kill -9 2>/dev/null
        echo -e "${GREEN}   ✅ Frontend stopped${NC}"
    fi
    
    # Kill simulator by name
    if pgrep -f "realtime_simulator.py" >/dev/null 2>&1; then
        echo -e "${YELLOW}   Killing Simulator...${NC}"
        pkill -f "realtime_simulator.py"
        echo -e "${GREEN}   ✅ Simulator stopped${NC}"
    fi
else
    # Kill by PIDs
    echo -e "${YELLOW}🔍 Reading PIDs from logs/pids.txt...${NC}"
    
    while IFS= read -r pid; do
        if ps -p $pid > /dev/null 2>&1; then
            echo -e "${YELLOW}   Killing process $pid...${NC}"
            kill -9 $pid 2>/dev/null
            echo -e "${GREEN}   ✅ Process $pid stopped${NC}"
        else
            echo -e "${YELLOW}   ⚠️  Process $pid not running${NC}"
        fi
    done < logs/pids.txt
    
    # Remove PIDs file
    rm logs/pids.txt
fi

echo ""
echo -e "${GREEN}============================================================${NC}"
echo -e "${GREEN}✅ All services stopped${NC}"
echo -e "${GREEN}============================================================${NC}"
echo ""

# Optional: Clean up realtime_changes.csv
read -p "Do you want to delete realtime_changes.csv? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    if [ -f "realtime_changes.csv" ]; then
        rm realtime_changes.csv
        echo -e "${GREEN}✅ realtime_changes.csv deleted${NC}"
    fi
fi

echo ""
echo -e "${BLUE}To start again, run: ./START_SYSTEM.sh${NC}"
echo ""

