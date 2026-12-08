import { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Box,
  Typography,
  useTheme,
  CircularProgress,
  Card,
  Tabs,
  Tab,
  alpha,
  Chip,
  Button,
} from '@mui/material';
import { Radio, Activity, TrendingUp, Wifi } from 'lucide-react';
import apiService from '../services/api';
import RealTimeGraph from '../components/RealTimeGraph';
import LatestIterationTable from '../components/LatestIterationTable';
import ClientsTable from '../components/ClientsTable';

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

const AccessPointsPage = () => {
  const theme = useTheme();
  const navigate = useNavigate();
  const { apName } = useParams();
  const [accessPoints, setAccessPoints] = useState([]);
  const [loading, setLoading] = useState(true);
  const [latestIteration, setLatestIteration] = useState(0);
  const [selectedMetric, setSelectedMetric] = useState(0);

  useEffect(() => {
    const fetchAccessPoints = async () => {
      try {
        const data = await apiService.getAccessPoints();
        setAccessPoints(data.access_points || []);
        setLatestIteration(data.latest_iteration || 0);
        setLoading(false);
      } catch (error) {
        console.error('Error fetching access points:', error);
        setLoading(false);
      }
    };

    fetchAccessPoints();
    // Poll every 0.5 seconds for real-time updates
    const interval = setInterval(fetchAccessPoints, 500);
    return () => clearInterval(interval);
  }, []);

  const handleAccessPointClick = (ap) => {
    navigate(`/ap/${ap}`);
  };

  const handleTabChange = (event, newValue) => {
    setSelectedMetric(newValue);
  };

  // If no access point is selected, show the first one or a default view
  const selectedAP = apName || (accessPoints.length > 0 ? accessPoints[0] : null);

  // Auto-navigate to first access point if none selected
  useEffect(() => {
    if (!apName && accessPoints.length > 0) {
      navigate(`/ap/${accessPoints[0]}`, { replace: true });
    }
  }, [apName, accessPoints, navigate]);

  const currentMetric = METRICS[selectedMetric];
  const Icon = currentMetric?.icon || TrendingUp;

  const isActive = (ap) => {
    return selectedAP === ap;
  };

  return (
    <Box
      sx={{
        width: '100%',
        minHeight: 'calc(100vh - 48px)',
        p: 3,
        display: 'flex',
        flexDirection: 'column',
        gap: 3,
      }}
    >
      {/* Top Row: Access Points List (20%) | Graph (80%) */}
      <Box sx={{ display: 'flex', gap: 3, flex: 1, minHeight: 0 }}>
        {/* Access Points List Tile - 20% */}
        <Card
          elevation={0}
          sx={{
            width: '20%',
            backgroundColor: 'background.paper',
            borderRadius: '16px',
            p: 2.4,
            boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
          }}
        >
          <Box sx={{ mb: 2, flexShrink: 0 }}>
            <Typography
              variant="h6"
              sx={{
                fontWeight: 700,
                color: 'text.primary',
                mb: 0.8,
                fontSize: '1rem',
              }}
            >
              Access Points
            </Typography>
            {latestIteration > 0 && (
              <Typography variant="caption" sx={{ color: 'text.secondary', fontSize: '0.7rem' }}>
                Iteration: {latestIteration}
              </Typography>
            )}
          </Box>

          <Box
            sx={{
              flex: 1,
              overflowY: 'auto',
              overflowX: 'hidden',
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
            {loading ? (
              <Box sx={{ display: 'flex', justifyContent: 'center', py: 3.2 }}>
                <CircularProgress size={24} />
              </Box>
            ) : accessPoints.length === 0 ? (
              <Typography
                variant="body2"
                sx={{
                  px: 1.6,
                  py: 1.6,
                  color: 'text.secondary',
                  textAlign: 'center',
                  fontSize: '0.875rem',
                }}
              >
                No access points available.
                <br />
                <Typography variant="caption" sx={{ fontSize: '0.7rem' }}>
                  Start the backend services.
                </Typography>
              </Typography>
            ) : (
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                {accessPoints.map((ap) => (
                  <Button
                    key={ap}
                    onClick={() => handleAccessPointClick(ap)}
                    fullWidth
                    sx={{
                      justifyContent: 'flex-start',
                      px: 2,
                      py: 1.5,
                      borderRadius: '10px',
                      textTransform: 'none',
                      backgroundColor: isActive(ap) ? 'primary.main' : 'transparent',
                      color: isActive(ap) ? 'primary.contrastText' : 'text.primary',
                      '&:hover': {
                        backgroundColor: isActive(ap) ? 'primary.dark' : 'action.hover',
                      },
                      transition: 'all 0.2s ease',
                    }}
                  >
                    <Radio
                      size={16}
                      style={{
                        marginRight: 12,
                        color: isActive(ap) ? 'white' : theme.palette.primary.main,
                      }}
                    />
                    <Typography
                      sx={{
                        fontWeight: 600,
                        fontSize: '0.875rem',
                      }}
                    >
                      {ap.replace('ACCESS_POINT_', 'AP-')}
                    </Typography>
                  </Button>
                ))}
              </Box>
            )}
          </Box>
        </Card>

        {/* Graph Tile - 80% */}
        <Card
          elevation={0}
          sx={{
            width: '80%',
            backgroundColor: 'background.paper',
            borderRadius: '16px',
            boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
          }}
        >
          {selectedAP ? (
            <>
              {/* Header */}
              <Box
                sx={{
                  p: 2.4,
                  pb: 0,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 1.6,
                  flexShrink: 0,
                }}
              >
                <Box
                  sx={{
                    width: 45,
                    height: 45,
                    borderRadius: '16px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    backgroundColor: theme.palette.primary.main,
                  }}
                >
                  <Radio size={22} color="white" />
                </Box>
                <Box sx={{ flexGrow: 1 }}>
                  <Typography
                    variant="h3"
                    sx={{
                      fontWeight: 800,
                      mb: 0.4,
                      fontSize: '1.4rem',
                      background: `linear-gradient(135deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.dark} 100%)`,
                      WebkitBackgroundClip: 'text',
                      WebkitTextFillColor: 'transparent',
                      backgroundClip: 'text',
                    }}
                  >
                    {selectedAP ? selectedAP.replace('ACCESS_POINT_', 'AP-') : 'Access Point'}
                  </Typography>
                  <Typography
                    variant="body1"
                    sx={{ color: 'text.secondary', fontWeight: 500, fontSize: '0.700rem' }}
                  >
                    Real-time Performance Metrics
                  </Typography>
                </Box>
                <Chip
                  label="LIVE"
                  sx={{
                    background: `linear-gradient(135deg, ${theme.palette.success.main} 0%, ${theme.palette.success.dark} 100%)`,
                    color: 'white',
                    fontWeight: 700,
                    fontSize: '0.7rem',
                    px: 1.6,
                    py: 2,
                  }}
                />
              </Box>

              {/* Metric Tabs */}
              <Tabs
                value={selectedMetric}
                onChange={handleTabChange}
                variant="scrollable"
                scrollButtons="auto"
                sx={{
                  borderBottom: 1,
                  borderColor: 'divider',
                  px: 2.4,
                  flexShrink: 0,
                  '& .MuiTab-root': {
                    minHeight: 64,
                    flex: 1,
                    maxWidth: 'none',
                    px: 1.2,
                    py: 1.6,
                    fontWeight: 700,
                    fontSize: '0.76rem',
                    textTransform: 'none',
                    transition: 'all 0.3s',
                    '&:hover': {
                      background: alpha(theme.palette.primary.main, 0.05),
                    },
                    '&.Mui-selected': {
                      color: theme.palette.primary.main,
                    },
                  },
                  '& .MuiTabs-indicator': {
                    height: 3,
                    borderRadius: '3px 3px 0 0',
                    background: `linear-gradient(90deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.light} 100%)`,
                  },
                }}
              >
                {METRICS.map((metric, index) => {
                  const MetricIcon = metric.icon;
                  return (
                    <Tab
                      key={metric.id}
                      label={
                        <Box
                          sx={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: 1.2,
                            flexDirection: 'column',
                          }}
                        >
                          <MetricIcon size={16} />
                          <Typography variant="body2" sx={{ fontWeight: 600, fontSize: '0.65rem' }}>
                            {metric.label}
                          </Typography>
                        </Box>
                      }
                      value={index}
                    />
                  );
                })}
              </Tabs>

              {/* Graph Content */}
              <Box
                sx={{
                  flex: 1,
                  p: 2.4,
                  minHeight: 0,
                  display: 'flex',
                  flexDirection: 'column',
                }}
              >
                <Box
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 1.6,
                    mb: 2.4,
                    flexShrink: 0,
                  }}
                >
                  <Box
                    sx={{
                      width: 38,
                      height: 38,
                      borderRadius: '13px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      backgroundColor: theme.palette[currentMetric.color].main,
                    }}
                  >
                    <Icon size={14} color="white" />
                  </Box>
                  <Box>
                    <Typography variant="h5" sx={{ fontWeight: 800, fontSize: '1.05rem' }}>
                      {currentMetric.label}
                    </Typography>
                    <Typography
                      variant="caption"
                      sx={{ color: 'text.secondary', fontWeight: 600, fontSize: '0.65rem' }}
                    >
                      Last 10 iterations • ~60 seconds window • Updates every 2s
                    </Typography>
                  </Box>
                </Box>

                {/* Real-time Graph */}
                <Box sx={{ flex: 1, minHeight: 0 }}>
                  <RealTimeGraph apName={selectedAP} metric={currentMetric.id} />
                </Box>
              </Box>
            </>
          ) : (
            <Box
              sx={{
                flex: 1,
                display: 'flex',
                justifyContent: 'center',
                alignItems: 'center',
                flexDirection: 'column',
                gap: 2,
              }}
            >
              <Typography variant="h6" color="text.secondary">
                No access points available
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Start the backend services to see access points
              </Typography>
            </Box>
          )}
        </Card>
      </Box>

      {/* Bottom Row: Latest Iteration (40%) | Connected Clients (60%) */}
      <Box sx={{ display: 'flex', gap: 3, minHeight: 0, flex: 1 }}>
        {/* Latest Iteration Tile - 40% */}
        <Box sx={{ width: '40%', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
          {selectedAP && <LatestIterationTable apName={selectedAP} />}
        </Box>

        {/* Connected Clients Tile - 60% */}
        <Box sx={{ width: '60%', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
          {selectedAP && <ClientsTable apName={selectedAP} />}
        </Box>
      </Box>
    </Box>
  );
};

export default AccessPointsPage;
