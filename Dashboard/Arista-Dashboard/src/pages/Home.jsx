import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Typography,
  Divider,
  useTheme,
  Chip,
  Card,
} from '@mui/material';
import {
  Radio,
  Users,
  Wifi,
  Activity,
  TrendingUp,
  Clock,
  CheckCircle,
  AlertCircle,
  XCircle,
} from 'lucide-react';
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Legend,
  Tooltip,
} from 'recharts';
import apiService from '../services/api';
import KpiCard from '../components/KpiCard';
import GridVisualization from '../components/GridVisualization';

// Metrics configuration
const METRICS = [
  {
    id: 'median_downlink_throughput_edge',
    label: 'Median Downlink Throughput',
    icon: TrendingUp,
    color: 'primary',
  },
  {
    id: 'p50_throughput',
    label: 'P50 Throughput',
    icon: TrendingUp,
    color: 'info',
  },
  {
    id: 'p95_retry_rate',
    label: 'P95 Retry Rate',
    icon: Activity,
    color: 'warning',
  },
  {
    id: 'uplink_per_p95',
    label: 'Uplink PER P95',
    icon: Wifi,
    color: 'error',
  },
  {
    id: 'uplink_mcs_p50',
    label: 'Uplink MCS P50',
    icon: Activity,
    color: 'success',
  },
  {
    id: 'downlink_mcs_p50',
    label: 'Downlink MCS P50',
    icon: Activity,
    color: 'secondary',
  },
];

// Client data to calculate total clients
const CLIENT_DATA = {
  ACCESS_POINT_1: [
    { id: 'iPhone-User-1', rssi: -55, snr: 35, uplink: 120, downlink: 350 },
    { id: 'Laptop-Admin', rssi: -60, snr: 32, uplink: 80, downlink: 280 },
    { id: 'Pixel-Guest', rssi: -65, snr: 29, uplink: 75, downlink: 250 },
    { id: 'Smart-TV', rssi: -58, snr: 34, uplink: 10, downlink: 150 },
  ],
  ACCESS_POINT_2: [
    { id: 'MacBook-Dev', rssi: -50, snr: 40, uplink: 250, downlink: 600 },
    { id: 'Galaxy-S23', rssi: -62, snr: 31, uplink: 110, downlink: 320 },
    { id: 'Work-PC', rssi: -59, snr: 33, uplink: 130, downlink: 400 },
  ],
  ACCESS_POINT_3: [
    { id: 'Client-A', rssi: -70, snr: 25, uplink: 40, downlink: 100 },
    { id: 'Client-B', rssi: -72, snr: 24, uplink: 35, downlink: 90 },
    { id: 'Client-C', rssi: -68, snr: 27, uplink: 50, downlink: 120 },
    { id: 'Client-D', rssi: -75, snr: 22, uplink: 30, downlink: 80 },
    { id: 'Client-E', rssi: -71, snr: 25, uplink: 45, downlink: 110 },
  ],
  ACCESS_POINT_4: [
    { id: 'iPad-Pro', rssi: -53, snr: 38, uplink: 180, downlink: 500 },
    { id: 'Surface-Book', rssi: -56, snr: 36, uplink: 150, downlink: 450 },
  ],
};

// Calculate total clients
const getTotalClients = () => {
  return Object.values(CLIENT_DATA).reduce((total, clients) => total + clients.length, 0);
};

// Dummy timeline data
const TIMELINE_DATA = [
  {
    id: 1,
    timestamp: '2024-01-15 10:30:00',
    title: 'System Initialization',
    description: 'Network system started successfully',
    status: 'success',
    details: {
      duration: '2.5 seconds',
      components: ['Access Points', 'Network Controller', 'Database'],
      metrics: {
        'APs Online': 4,
        'Initial Clients': 8,
        'Network Health': '98%',
      },
    },
  },
  {
    id: 2,
    timestamp: '2024-01-15 10:35:22',
    title: 'Configuration Update',
    description: 'Applied new RF optimization settings',
    status: 'info',
    details: {
      duration: '15 seconds',
      components: ['RF Controller', 'Channel Planner'],
      metrics: {
        'Channels Updated': 12,
        'Power Levels Adjusted': 8,
        'Interference Reduced': '23%',
      },
    },
  },
  {
    id: 3,
    timestamp: '2024-01-15 11:15:45',
    title: 'Client Connection Spike',
    description: 'Multiple new clients connected simultaneously',
    status: 'warning',
    details: {
      duration: '45 seconds',
      components: ['DHCP Server', 'Authentication Service'],
      metrics: {
        'New Clients': 15,
        'Peak Throughput': '850 Mbps',
        'Load Balance': 'Active',
      },
    },
  },
  {
    id: 4,
    timestamp: '2024-01-15 12:00:10',
    title: 'Maintenance Window',
    description: 'Scheduled firmware update completed',
    status: 'success',
    details: {
      duration: '5 minutes',
      components: ['Firmware Manager', 'AP Controllers'],
      metrics: {
        'APs Updated': 4,
        'Downtime': '0 seconds',
        'Version': 'v2.4.1',
      },
    },
  },
  {
    id: 5,
    timestamp: '2024-01-15 13:22:33',
    title: 'Performance Alert',
    description: 'High retry rate detected on AP-2',
    status: 'error',
    details: {
      duration: '30 seconds',
      components: ['Monitoring Service', 'Alert System'],
      metrics: {
        'Retry Rate': '12.5%',
        'Affected Clients': 3,
        'Resolution': 'Auto-adjusted',
      },
    },
  },
  {
    id: 6,
    timestamp: '2024-01-15 14:45:00',
    title: 'Network Optimization',
    description: 'Automatic channel reassignment completed',
    status: 'success',
    details: {
      duration: '2 minutes',
      components: ['Channel Optimizer', 'RF Analyzer'],
      metrics: {
        'Channels Reassigned': 6,
        'SNR Improvement': '+8 dB',
        'Throughput Gain': '+15%',
      },
    },
  },
];

// Prepare chart data for clients distribution
const getClientsChartData = () => {
  return Object.entries(CLIENT_DATA).map(([apName, clients]) => ({
    name: apName.replace('ACCESS_POINT_', 'AP-'),
    value: clients.length,
    fullName: apName,
  }));
};

const Home = () => {
  const theme = useTheme();
  const navigate = useNavigate();
  const [selectedChart, setSelectedChart] = useState('clients');
  const [summary, setSummary] = useState({
    total_aps: 0,
    accepted_changes: 0,
    rejected_changes: 0,
    total_iterations: 0,
    avg_throughput: 0,
    avg_p50_throughput: 0,
    avg_retry_rate: 0,
  });
  const [accessPoints, setAccessPoints] = useState([]);
  const [selectedAP, setSelectedAP] = useState(null);
  const [apMetrics, setApMetrics] = useState({});
  const [selectedTimelineItem, setSelectedTimelineItem] = useState(null);
  const [apLocations, setApLocations] = useState([]);

  // Random values for AP density and RF health
  const [apDensity] = useState((Math.random() * 50 + 10).toFixed(1)); // Random between 10-60
  const [rfHealth] = useState((Math.random() * 20 + 80).toFixed(1)); // Random between 80-100

  useEffect(() => {
    const fetchData = async () => {
      try {
        // Fetch dashboard summary
        const summaryData = await apiService.getDashboardSummary();
        setSummary(summaryData);

        // Fetch access points
        const apData = await apiService.getAccessPoints();
        const aps = apData.access_points || [];
        setAccessPoints(aps);
        
        // Set first AP as selected if none selected
        if (aps.length > 0 && !selectedAP) {
          setSelectedAP(aps[0]);
        }
      } catch (error) {
        console.error('Error fetching data:', error);
      }
    };

    fetchData();
    // Poll every 3 seconds for updates
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);

  // Fetch metrics for selected AP
  useEffect(() => {
    const fetchAPMetrics = async () => {
      if (!selectedAP) return;

      try {
        const apData = await apiService.getAPData(selectedAP);
        const data = apData.data || [];

        if (data.length === 0) {
          setApMetrics({});
          return;
        }

        // Calculate averages for each metric from last 11 iterations
        const averages = {};
        METRICS.forEach((metric) => {
          const values = data
            .map((item) => item[metric.id])
            .filter((val) => val !== undefined && val !== null && !isNaN(val));
          
          if (values.length > 0) {
            averages[metric.id] = values.reduce((sum, val) => sum + val, 0) / values.length;
          } else {
            averages[metric.id] = 0;
          }
        });

        setApMetrics(averages);
      } catch (error) {
        console.error('Error fetching AP metrics:', error);
      }
    };

    fetchAPMetrics();
    // Poll every 3 seconds for real-time updates
    const interval = setInterval(fetchAPMetrics, 3000);
    return () => clearInterval(interval);
  }, [selectedAP]);

  // Fetch AP locations for grid visualization
  useEffect(() => {
    const fetchAPLocations = async () => {
      try {
        const data = await apiService.getAPLocations();
        setApLocations(data.locations || []);
      } catch (error) {
        console.error('Error fetching AP locations:', error);
        setApLocations([]);
      }
    };

    fetchAPLocations();
    // Poll every 5 seconds for location updates
    const interval = setInterval(fetchAPLocations, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleKpiClick = (kpiId) => {
    if (kpiId === 1) {
      setSelectedChart('clients');
    } else if (kpiId === 2) {
      setSelectedChart('activeApis');
    } else if (kpiId === 3) {
      setSelectedChart('apDensity');
    } else if (kpiId === 4) {
      setSelectedChart('rfHealth');
    }
  };

  const handlePieSegmentClick = (data) => {
    if (data && data.fullName) {
      navigate(`/ap/${data.fullName}`);
    }
  };

  const handleSummaryBoxClick = (apName) => {
    navigate(`/ap/${apName}`);
  };

  const totalClients = getTotalClients();

  return (
    <Box
      sx={{
        minHeight: '100%',
        bgcolor: 'background.default',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      {/* Main Content */}
      <Box
        sx={{
          flex: 1,
          px: { xs: 1, md: 1.5 },
          pb: { xs: 1, md: 1.5 },
          pt: { xs: 0.5, md: 1 },
          display: 'flex',
          flexDirection: 'column',
          gap: 1,
          overflow: 'hidden',
          minHeight: 0,
        }}
      >
        {/* Main Grid - KPIs and Chart */}
        <Box
          sx={{
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'flex-start',
            flex: '1 1 50%',
            minHeight: 0,
            overflow: 'hidden',
            transform: 'scaleY(0.9)',
            transform: 'scaleX(1.025)',
            transformOrigin: 'top center',
          }}
        >
          <Box
            sx={{
              display: 'flex',
              flexDirection: { xs: 'column', lg: 'row' },
              width: { xs: '100%', lg: '92%' },
              maxWidth: { lg: '1600px' },
              gap: 1.4,
            }}
          >
            {/* Left Column - Header + KPI Cards */}
            <Box
              sx={{
                width: { xs: '100%', lg: '45%' },
                px: 2,
                pb: 2,
                pt: 0,
                display: 'flex',
                flexDirection: 'column',
                gap: 1.5,
              }}
            >
            {/* Header */}
            <Box sx={{ mb: 0.25, pt: 0 }}>
              <Typography
                variant="h5"
                sx={{
                  fontSize: '1rem',
                  fontWeight: 600,
                  color: 'text.primary',
                  mb: 0,
                }}
              >
                Overview
              </Typography>
              <Typography
                variant="body2"
                sx={{
                  color: 'text.secondary',
                  fontSize: '0.7rem',
                }}
              >
                Select the metric to visualize it on right !
              </Typography>
            </Box>

            {/* KPI Cards */}
            <Box
              sx={{
                display: 'grid',
                gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)' },
                gap: 1.5,
                flex: 1,
                minHeight: 0,
              }}
            >
              <KpiCard
                title="Clients"
                value={totalClients}
                description="Total connected clients"
                icon={Users}
                onClick={() => handleKpiClick(1)}
                isSelected={selectedChart === 'clients'}
                color="success"
              />
              <KpiCard
                title="Active APs"
                value={summary.total_aps}
                description="Currently active access points"
                icon={Radio}
                onClick={() => handleKpiClick(2)}
                isSelected={selectedChart === 'activeApis'}
                color="primary"
              />
              <KpiCard
                title="AP Density"
                value={apDensity}
                description="Access points per area"
                icon={Wifi}
                onClick={() => handleKpiClick(3)}
                isSelected={selectedChart === 'apDensity'}
                color="info"
              />
              <KpiCard
                title="RF Health"
                value={`${rfHealth}%`}
                description="Radio frequency health"
                icon={Activity}
                onClick={() => handleKpiClick(4)}
                isSelected={selectedChart === 'rfHealth'}
                color="warning"
              />
            </Box>
          </Box>

            {/* Chart Section */}
            <Box
              sx={{
                width: { xs: '100%', lg: '55%' },
                p: 2,
              }}
            >
            {selectedChart === 'activeApis' ? (
              <Box
                sx={{
                  height: '100%',
                  display: 'flex',
                  flexDirection: 'column',
                  bgcolor: 'background.paper',
                  border: 'none',
                  borderRadius: '16px',
                  overflow: 'hidden',
                  boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
                  minHeight: 0,
                }}
              >
                {/* AP Selector */}
                <Box
                  sx={{
                    p: 1,
                    borderBottom: 1,
                    borderColor: 'rgba(22, 50, 91, 0.2)',
                    overflowX: 'auto',
                    '&::-webkit-scrollbar': {
                      height: '6px',
                    },
                    '&::-webkit-scrollbar-track': {
                      backgroundColor: 'action.hover',
                    },
                    '&::-webkit-scrollbar-thumb': {
                      backgroundColor: 'text.secondary',
                      borderRadius: '3px',
                    },
                  }}
                >
                  <Box
                    sx={{
                      display: 'flex',
                      gap: 1,
                      minWidth: 'max-content',
                    }}
                  >
                    {accessPoints.map((ap) => (
                      <Chip
                        key={ap}
                        label={ap.replace('ACCESS_POINT_', 'AP-')}
                        onClick={() => setSelectedAP(ap)}
                        size="small"
                        sx={{
                          cursor: 'pointer',
                          backgroundColor: selectedAP === ap ? 'primary.main' : 'action.hover',
                          color: selectedAP === ap ? 'primary.contrastText' : 'text.primary',
                          '&:hover': {
                            backgroundColor: selectedAP === ap ? 'primary.dark' : 'action.selected',
                          },
                        }}
                      />
                    ))}
                  </Box>
                </Box>

                {/* Metrics Grid */}
                {selectedAP && (
                  <Box
                    sx={{
                      flex: 1,
                      display: 'grid',
                      gridTemplateColumns: 'repeat(3, 1fr)',
                      gridTemplateRows: 'repeat(2, 1fr)',
                      gap: 1.25,
                      p: 1.5,
                      overflow: 'auto',
                      backgroundColor: theme.palette.mode === 'dark' 
                        ? 'rgba(22, 50, 91, 0.15)' 
                        : 'rgba(22, 50, 91, 0.05)',
                      minHeight: 0,
                    }}
                  >
                    {METRICS.map((metric, index) => {
                      const Icon = metric.icon;
                      const value = apMetrics[metric.id] || 0;
                      const formattedValue = value.toFixed(5);

                      return (
                        <Card
                          key={metric.id}
                          elevation={0}
                          sx={{
                            border: 'none',
                            borderRadius: '14px',
                            p: 1.25,
                            display: 'flex',
                            flexDirection: 'column',
                            justifyContent: 'center',
                            alignItems: 'center',
                            gap: 0.5,
                            backgroundColor: 'background.paper',
                            boxShadow: `0px 3px 8px ${theme.palette[metric.color].main}20, 0px 1px 4px ${theme.palette[metric.color].main}15`,
                            transition: 'all 0.3s ease',
                            '&:hover': {
                              backgroundColor: theme.palette.mode === 'dark' 
                                ? `rgba(22, 50, 91, 0.15)` 
                                : `rgba(22, 50, 91, 0.08)`,
                              transform: 'translateY(-2px)',
                              boxShadow: `0px 8px 20px ${theme.palette[metric.color].main}35, 0px 4px 10px ${theme.palette[metric.color].main}25`,
                            },
                          }}
                        >
                          <Icon
                            size={20}
                            style={{ color: theme.palette[metric.color].main }}
                          />
                          <Typography
                            variant="caption"
                            sx={{
                              color: 'text.secondary',
                              fontSize: '0.7rem',
                              fontWeight: 600,
                              textAlign: 'center',
                              textTransform: 'uppercase',
                              letterSpacing: '0.5px',
                              lineHeight: 1.2,
                            }}
                          >
                            {metric.label}
                          </Typography>
                          <Typography
                            variant="body2"
                            sx={{
                              fontWeight: 700,
                              fontSize: '0.85rem',
                              color: 'text.primary',
                              textAlign: 'center',
                              lineHeight: 1.3,
                            }}
                          >
                            {formattedValue}
                          </Typography>
                        </Card>
                      );
                    })}
                  </Box>
                )}

                {!selectedAP && (
                  <Box
                    sx={{
                      flex: 1,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    <Typography
                      variant="body2"
                      sx={{
                        color: 'text.secondary',
                        fontSize: '0.875rem',
                      }}
                    >
                      No access points available
                    </Typography>
                  </Box>
                )}
              </Box>
            ) : selectedChart === 'clients' ? (
              <Box
                sx={{
                  height: '100%',
                  display: 'flex',
                  flexDirection: 'column',
                  bgcolor: 'background.paper',
                  border: 'none',
                  borderRadius: '16px',
                  p: 1.5,
                  boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
                  minHeight: 0,
                }}
              >
                <Typography
                  variant="h6"
                  sx={{
                    fontWeight: 600,
                    mb: 1,
                    color: 'text.primary',
                    fontSize: '0.9rem',
                  }}
                >
                  Client Distribution by Access Point
                </Typography>
                <Box sx={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: 0, py: 1 }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={getClientsChartData()}
                        cx="50%"
                        cy="100%"
                        startAngle={180}
                        endAngle={0}
                        innerRadius={80}
                        outerRadius={140}
                        paddingAngle={2}
                        dataKey="value"
                        label={({ name, value }) => `${name}: ${value}`}
                        onClick={handlePieSegmentClick}
                        style={{ cursor: 'pointer' }}
                        isAnimationActive={false}
                      >
                        {getClientsChartData().map((entry, index) => (
                          <Cell
                            key={`cell-${index}`}
                            fill={
                              [
                                theme.palette.primary.main,
                                theme.palette.success.main,
                                theme.palette.info.main,
                                theme.palette.warning.main,
                              ][index % 4]
                            }
                          />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend
                        verticalAlign="bottom"
                        height={36}
                        formatter={(value, entry) => `${entry.payload.name}: ${entry.payload.value} clients`}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                </Box>
                <Box
                  sx={{
                    mt: 1,
                    pt: 1,
                    borderTop: 1,
                    borderColor: 'rgba(22, 50, 91, 0.2)',
                    display: 'flex',
                    justifyContent: 'space-around',
                    flexWrap: 'wrap',
                    gap: 1,
                  }}
                >
                  {getClientsChartData().map((item, index) => (
                    <Box
                      key={item.name}
                      onClick={() => handleSummaryBoxClick(item.fullName)}
                      sx={{
                        textAlign: 'center',
                        cursor: 'pointer',
                        p: 1,
                        borderRadius: 1,
                        transition: 'all 0.2s',
                        '&:hover': {
                          backgroundColor: 'action.hover',
                          transform: 'scale(1.05)',
                        },
                      }}
                    >
                      <Typography
                        variant="caption"
                        sx={{
                          color: 'text.secondary',
                          fontSize: '0.75rem',
                          display: 'block',
                          mb: 0.5,
                        }}
                      >
                        {item.name}
                      </Typography>
                      <Typography
                        variant="h6"
                        sx={{
                          fontWeight: 700,
                          color: [
                            theme.palette.primary.main,
                            theme.palette.success.main,
                            theme.palette.info.main,
                            theme.palette.warning.main,
                          ][index % 4],
                        }}
                      >
                        {item.value}
                      </Typography>
                    </Box>
                  ))}
                </Box>
              </Box>
            ) : selectedChart === 'apDensity' ? (
              <GridVisualization
                apLocations={apLocations}
                selectedAPs={[]}
              />
            ) : (
              <Box
                sx={{
                  height: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  bgcolor: 'background.paper',
                  border: 'none',
                  borderRadius: '16px',
                  p: 1.5,
                  boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
                  minHeight: 0,
                }}
              >
                <Typography
                  variant="body1"
                  sx={{
                    color: 'text.secondary',
                    fontSize: '0.875rem',
                  }}
                >
                  Chart for {selectedChart} will be displayed here
                </Typography>
              </Box>
            )}
            </Box>
          </Box>
        </Box>

        {/* Vertical Timeline Section */}
        <Box
          sx={{
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'flex-start',
            flex: '1 1 50%',
            minHeight: 0,
            overflow: 'hidden',
          }}
        >
          <Box
            sx={{
              display: 'flex',
              gap: 2,
              flexDirection: { xs: 'column', lg: 'row' },
              width: { xs: '100%', lg: '92%' },
              maxWidth: { lg: '1600px' },
            }}
          >
            {/* Timeline - Left Side */}
            <Box
              sx={{
                width: { xs: '100%', lg: '40%' },
                bgcolor: 'background.paper',
                borderRadius: '16px',
                p: 1.5,
                boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
                display: 'flex',
                flexDirection: 'column',
                overflow: 'hidden',
                height: { xs: '340px', lg: '370px' },
              }}
            >
            <Typography
              variant="h6"
              sx={{
                fontWeight: 600,
                mb: 1.5,
                color: 'text.primary',
                display: 'flex',
                alignItems: 'center',
                gap: 0.75,
                fontSize: '0.95rem',
                flexShrink: 0,
              }}
            >
              <Clock size={18} />
              Activity Timeline
            </Typography>
            <Box 
              sx={{ 
                position: 'relative', 
                flex: 1, 
                overflowY: 'auto', 
                overflowX: 'hidden',
                minHeight: 0,
                '&::-webkit-scrollbar': {
                  width: '8px',
                },
                '&::-webkit-scrollbar-track': {
                  backgroundColor: 'action.hover',
                  borderRadius: '4px',
                },
                '&::-webkit-scrollbar-thumb': {
                  backgroundColor: 'text.secondary',
                  borderRadius: '4px',
                  '&:hover': {
                    backgroundColor: 'text.primary',
                  },
                },
              }}
            >
              {/* Timeline Line */}
              <Box
                sx={{
                  position: 'absolute',
                  left: '17px',
                  top: 0,
                  bottom: 0,
                  width: '2px',
                  bgcolor: 'divider',
                  zIndex: 0,
                }}
              />
              
              {/* Timeline Items */}
              <Box sx={{ position: 'relative', zIndex: 1 }}>
                {TIMELINE_DATA.map((item, index) => {
                  const getStatusColor = () => {
                    switch (item.status) {
                      case 'success':
                        return theme.palette.success.main;
                      case 'warning':
                        return theme.palette.warning.main;
                      case 'error':
                        return theme.palette.error.main;
                      default:
                        return theme.palette.info.main;
                    }
                  };

                  const getStatusIcon = () => {
                    switch (item.status) {
                      case 'success':
                        return CheckCircle;
                      case 'warning':
                        return AlertCircle;
                      case 'error':
                        return XCircle;
                      default:
                        return Clock;
                    }
                  };

                  const StatusIcon = getStatusIcon();
                  const isSelected = selectedTimelineItem?.id === item.id;

                  return (
                    <Box
                      key={item.id}
                      onClick={() => setSelectedTimelineItem(item)}
                      sx={{
                        position: 'relative',
                        pl: 5,
                        pb: 2,
                        cursor: 'pointer',
                        transition: 'all 0.2s ease',
                        '&:hover': {
                          transform: 'translateX(2px)',
                        },
                      }}
                    >
                      {/* Timeline Dot */}
                      <Box
                        sx={{
                          position: 'absolute',
                          left: '9px',
                          top: '6px',
                          width: '16px',
                          height: '16px',
                          borderRadius: '50%',
                          bgcolor: isSelected ? getStatusColor() : 'background.paper',
                          border: `2px solid ${getStatusColor()}`,
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          zIndex: 2,
                          transition: 'all 0.2s ease',
                          boxShadow: isSelected
                            ? `0 0 0 3px ${getStatusColor()}20`
                            : 'none',
                        }}
                      >
                        <StatusIcon
                          size={8}
                          style={{
                            color: isSelected ? 'white' : getStatusColor(),
                          }}
                        />
                      </Box>

                      {/* Timeline Content */}
                      <Card
                        elevation={0}
                        sx={{
                          p: 1.25,
                          borderRadius: '10px',
                          bgcolor: isSelected
                            ? `${getStatusColor()}15`
                            : 'transparent',
                          border: `1px solid ${
                            isSelected ? getStatusColor() : 'transparent'
                          }`,
                          transition: 'all 0.2s ease',
                          '&:hover': {
                            bgcolor: `${getStatusColor()}10`,
                            borderColor: getStatusColor(),
                          },
                        }}
                      >
                        <Typography
                          variant="caption"
                          sx={{
                            color: 'text.secondary',
                            fontSize: '0.65rem',
                            display: 'block',
                            mb: 0.25,
                          }}
                        >
                          {item.timestamp}
                        </Typography>
                        <Typography
                          variant="subtitle2"
                          sx={{
                            fontWeight: 600,
                            color: 'text.primary',
                            mb: 0.25,
                            fontSize: '0.85rem',
                          }}
                        >
                          {item.title}
                        </Typography>
                        <Typography
                          variant="body2"
                          sx={{
                            color: 'text.secondary',
                            fontSize: '0.75rem',
                            lineHeight: 1.3,
                          }}
                        >
                          {item.description}
                        </Typography>
                      </Card>
                    </Box>
                  );
                })}
              </Box>
            </Box>
          </Box>

          {/* Details Panel - Right Side */}
          <Box
            sx={{
              width: { xs: '100%', lg: '60%' },
              bgcolor: 'background.paper',
              borderRadius: '16px',
              p: 2,
              boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
              display: 'flex',
              flexDirection: 'column',
              overflow: 'hidden',
              height: { xs: '340px', lg: '370px' },
            }}
          >
            {selectedTimelineItem ? (
              <Box 
                sx={{ 
                  flex: 1, 
                  overflowY: 'auto', 
                  overflowX: 'hidden',
                  minHeight: 0,
                  '&::-webkit-scrollbar': {
                    width: '8px',
                  },
                  '&::-webkit-scrollbar-track': {
                    backgroundColor: 'action.hover',
                    borderRadius: '4px',
                  },
                  '&::-webkit-scrollbar-thumb': {
                    backgroundColor: 'text.secondary',
                    borderRadius: '4px',
                    '&:hover': {
                      backgroundColor: 'text.primary',
                    },
                  },
                }}
              >
                <Typography
                  variant="h6"
                  sx={{
                    fontWeight: 600,
                    mb: 1.5,
                    color: 'text.primary',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 0.75,
                    fontSize: '0.95rem',
                    flexShrink: 0,
                  }}
                >
                  Event Details
                </Typography>

                <Box sx={{ mb: 1.5 }}>
                  <Typography
                    variant="subtitle1"
                    sx={{
                      fontWeight: 600,
                      color: 'text.primary',
                      mb: 0.5,
                      fontSize: '0.9rem',
                    }}
                  >
                    {selectedTimelineItem.title}
                  </Typography>
                  <Typography
                    variant="body2"
                    sx={{
                      color: 'text.secondary',
                      mb: 1,
                      fontSize: '0.8rem',
                    }}
                  >
                    {selectedTimelineItem.description}
                  </Typography>
                  <Chip
                    label={selectedTimelineItem.timestamp}
                    size="small"
                    icon={<Clock size={12} />}
                    sx={{ mb: 1, fontSize: '0.7rem' }}
                  />
                </Box>

                <Divider sx={{ my: 1.5 }} />

                <Box sx={{ mb: 1.5 }}>
                  <Typography
                    variant="subtitle2"
                    sx={{
                      fontWeight: 600,
                      color: 'text.primary',
                      mb: 1,
                      fontSize: '0.85rem',
                    }}
                  >
                    Duration
                  </Typography>
                  <Typography variant="body2" sx={{ color: 'text.secondary', fontSize: '0.8rem' }}>
                    {selectedTimelineItem.details.duration}
                  </Typography>
                </Box>

                <Box sx={{ mb: 1.5 }}>
                  <Typography
                    variant="subtitle2"
                    sx={{
                      fontWeight: 600,
                      color: 'text.primary',
                      mb: 1,
                      fontSize: '0.85rem',
                    }}
                  >
                    Components Involved
                  </Typography>
                  <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75 }}>
                    {selectedTimelineItem.details.components.map((component, idx) => (
                      <Chip
                        key={idx}
                        label={component}
                        size="small"
                        variant="outlined"
                        sx={{ fontSize: '0.7rem', height: '24px' }}
                      />
                    ))}
                  </Box>
                </Box>

                <Box>
                  <Typography
                    variant="subtitle2"
                    sx={{
                      fontWeight: 600,
                      color: 'text.primary',
                      mb: 1,
                      fontSize: '0.85rem',
                    }}
                  >
                    Metrics
                  </Typography>
                  <Box
                    sx={{
                      display: 'grid',
                      gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)' },
                      gap: 1,
                    }}
                  >
                    {Object.entries(selectedTimelineItem.details.metrics).map(
                      ([key, value], idx) => (
                        <Card
                          key={idx}
                          elevation={0}
                          sx={{
                            p: 1.25,
                            borderRadius: '10px',
                            bgcolor: 'action.hover',
                            border: '1px solid',
                            borderColor: 'divider',
                          }}
                        >
                          <Typography
                            variant="caption"
                            sx={{
                              color: 'text.secondary',
                              fontSize: '0.7rem',
                              display: 'block',
                              mb: 0.25,
                            }}
                          >
                            {key}
                          </Typography>
                          <Typography
                            variant="body1"
                            sx={{
                              fontWeight: 700,
                              color: 'text.primary',
                              fontSize: '0.9rem',
                            }}
                          >
                            {value}
                          </Typography>
                        </Card>
                      )
                    )}
                  </Box>
                </Box>
              </Box>
            ) : (
              <Box
                sx={{
                  flex: 1,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexDirection: 'column',
                  gap: 1.5,
                }}
              >
                <Clock size={36} style={{ color: theme.palette.text.secondary }} />
                <Typography
                  variant="body2"
                  sx={{
                    color: 'text.secondary',
                    textAlign: 'center',
                    fontSize: '0.85rem',
                  }}
                >
                  Select a timeline event to view details
                </Typography>
              </Box>
            )}
          </Box>
          </Box>
        </Box>
      </Box>
    </Box>
  );
};

export default Home;

