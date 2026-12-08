# 🎯 Dashboard Features

## Overview

The RRM-Plus Dashboard is a production-ready, real-time monitoring system for WiFi Radio Resource Management, built with the exact theme and design from the main Arista website.

## 🎨 Visual Design

### Layout
```
┌─────────────────────────────────────────────────────────┐
│                    Top Bar                    🌙/☀️ │
├────────────┬────────────────────────────────────────────┤
│            │                                            │
│   HOME     │          DASHBOARD HOME                    │
│            │  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐     │
│   ────     │  │ Stat │ │ Stat │ │ Stat │ │ Stat │     │
│            │  │ Card │ │ Card │ │ Card │ │ Card │     │
│   AP-1     │  └──────┘ └──────┘ └──────┘ └──────┘     │
│   AP-2     │  ┌──────┐ ┌──────┐                        │
│   AP-3     │  │ Stat │ │ Stat │                        │
│   AP-4     │  │ Card │ │ Card │                        │
│            │  └──────┘ └──────┘                        │
│   ────     │                                            │
│            │  Access Points Overview                     │
│  Arista    │  [AP-1] [AP-2] [AP-3] [AP-4]              │
│  Networks  │                                            │
└────────────┴────────────────────────────────────────────┘
```

## 🏠 Home Page Features

### Summary Statistics (6 Cards)

1. **Total Access Points**
   - Live count of active APs
   - Icon: Radio antenna
   - Color: Primary blue

2. **Accepted Changes**
   - Number of accepted RRM decisions
   - Shows rejected count
   - Trend indicator
   - Icon: Check circle
   - Color: Success green

3. **Total Iterations**
   - Processing cycle count
   - Icon: Activity waves
   - Color: Info blue

4. **Average Throughput**
   - Mean downlink throughput across all APs
   - Units: Mbps
   - Icon: Trending up
   - Color: Primary blue

5. **Average P50 Throughput**
   - 50th percentile throughput
   - Units: Mbps
   - Icon: Trending up
   - Color: Info blue

6. **Average Retry Rate**
   - P95 retry statistics
   - Units: Percentage
   - Negative trend (lower is better)
   - Icon: Activity
   - Color: Warning orange

### Access Points Overview
- Grid display of all active APs
- Live status indicators (pulsing green dot)
- Hover effects
- Click to navigate to detail page

### Real-Time Updates
- **Interval**: 3 seconds
- **Data Source**: `/api/dashboard/summary`
- **No Page Refresh**: Automatic polling

## 📡 Access Point Detail Page

### Header Section
- Large AP icon with gradient background
- AP name (e.g., "AP-1")
- "LIVE" indicator badge
- Subtitle: "Real-time Performance Metrics"

### Metric Tabs (6 Options)

```
┌─────────────────────────────────────────────────────────┐
│ [Median DL] [P50 Tput] [P95 Retry] [UL PER] [UL MCS] [DL MCS] │
└─────────────────────────────────────────────────────────┘
```

Each tab shows:
- Metric icon
- Full metric name
- Color-coded indicator

#### Metric Details:

1. **Median Downlink Throughput Edge**
   - Primary performance metric
   - Units: Mbps
   - Color: Primary blue

2. **P50 Throughput**
   - 50th percentile performance
   - Units: Mbps
   - Color: Info blue

3. **P95 Retry Rate**
   - Packet retry statistics
   - Units: Percentage
   - Color: Warning orange

4. **Uplink PER P95**
   - Packet error rate
   - Units: Percentage
   - Color: Error red

5. **Uplink MCS P50**
   - Modulation/coding scheme
   - Units: MCS index
   - Color: Success green

6. **Downlink MCS P50**
   - Downlink modulation
   - Units: MCS index
   - Color: Secondary purple

### Real-Time Graph

```
Value │                                    ╱╲
      │                                  ╱    ╲
      │                      ╱╲        ╱        
      │          ╱╲        ╱    ╲    ╱          
      │        ╱    ╲    ╱        ╲╱            
      │      ╱        ╲╱                        
      └──────────────────────────────────────►
        0s   10s  20s  30s  40s  50s  60s (NOW)
```

**Graph Features:**
- **X-Axis**: Time (0-60 seconds)
- **Y-Axis**: Metric value (auto-scaled)
- **Data Points**: Last 10 iterations
- **Update Rate**: 2 seconds
- **Animation**: Smooth scrolling from right to left
- **Reference Line**: "Now" marker at 60s
- **Gradient Fill**: Under the line
- **Interactive**: Hover for detailed tooltip

**Tooltip Shows:**
- Time offset from now
- Exact value with units
- Iteration number
- Reason/status

**Statistics Below Graph:**
- **Current**: Latest value
- **Average**: Mean of visible points
- **Range**: Min-Max values

## 🎨 Theme System

### Light Mode
- **Background**: Soft blue-white gradient
- **Cards**: White translucent glass (65% opacity)
- **Border**: Subtle blue accents
- **Text**: Dark grey on white
- **Shadows**: Soft blue-tinted

### Dark Mode
- **Background**: Deep blue-black gradient
- **Cards**: Dark grey translucent glass (70% opacity)
- **Border**: Brighter blue accents
- **Text**: Light grey/white
- **Shadows**: Deep black for contrast

### Glassmorphic Effects
- **Backdrop Blur**: 20px blur + 180% saturation
- **Transparency**: 65-85% opacity
- **Border**: 2px colored borders
- **Shadows**: Multi-layer 3D shadows
- **Hover**: Transform + enhanced shadows

### Animations
- **Card Hover**: Lift up 8px + scale 1.02
- **Button Hover**: Lift up 3px + scale 1.05
- **Graph**: Smooth line drawing (500ms)
- **Data Points**: Animated transitions
- **Theme Switch**: 300ms fade

## 🔄 Real-Time Updates

### Update Intervals

| Component | Interval | Endpoint |
|-----------|----------|----------|
| Sidebar AP List | 5 seconds | `/api/access-points` |
| Home Dashboard | 3 seconds | `/api/dashboard/summary` |
| AP Graphs | 2 seconds | `/api/data/all/:apName` |

### Data Flow

```
CSV Simulator (2-6s)
      ↓
  live_data.csv
      ↓
  API Server
      ↓
  React Polling (2-5s)
      ↓
  Component Update
      ↓
  Re-render + Animate
```

### Performance Optimizations
- **Polling**: Only active components poll
- **Cleanup**: Intervals cleared on unmount
- **Memoization**: Expensive computations cached
- **Conditional Rendering**: Loading/error states

## 📱 Responsive Design

### Breakpoints
- **Desktop**: 1920px+ (6 cards in row)
- **Laptop**: 1440px+ (3 cards in row)
- **Tablet**: 768px+ (2 cards in row)
- **Mobile**: 320px+ (1 card in row)

### Sidebar
- **Desktop**: Fixed 280px width
- **Mobile**: Collapsible drawer

### Graphs
- **All Sizes**: Responsive container
- **Mobile**: Optimized touch interactions

## 🎯 User Experience

### Loading States
- Circular progress indicators
- Skeleton screens for cards
- "Loading..." messages

### Error Handling
- Connection error messages
- Retry mechanisms
- Fallback UI

### Feedback
- Hover effects on all interactive elements
- Active states for selected items
- Loading indicators during updates
- Success/error toast notifications (optional)

## 🔐 Data Accuracy

### Graph Scrolling Logic
1. Fetch last 10 iterations from API
2. Calculate time offset (oldest=0s, newest=60s)
3. Normalize time values to 0-60 range
4. Auto-scale Y-axis to visible data
5. Animate new points from right
6. Remove old points from left

### Time Calculation
```javascript
timeValue = (index / (totalPoints - 1)) * 60
// Example: 
// Point 0 of 10: (0/9) * 60 = 0s
// Point 9 of 10: (9/9) * 60 = 60s
```

## 🎨 Component Library

All components use Material-UI with custom styling:
- **Box**: Layout containers
- **Card**: Content cards
- **Typography**: Text elements
- **Button**: Interactive elements
- **Drawer**: Sidebar navigation
- **Tabs**: Metric selection
- **CircularProgress**: Loading indicators
- **Chip**: Status badges
- **Grid**: Responsive layouts

## 🌟 Highlights

### Professional Design
- ✅ Matches main website exactly
- ✅ Consistent branding
- ✅ Modern glassmorphism
- ✅ Smooth animations

### Real-Time Performance
- ✅ Live data every 2 seconds
- ✅ Smooth scrolling graphs
- ✅ No page refreshes needed
- ✅ Efficient polling

### Developer Experience
- ✅ Clean code structure
- ✅ Reusable components
- ✅ Well-documented
- ✅ Easy to extend

### User Experience
- ✅ Intuitive navigation
- ✅ Clear visualizations
- ✅ Helpful tooltips
- ✅ Responsive design

---

**This dashboard is production-ready and built to scale!** 🚀

