import { useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  Box,
  Typography,
  Tabs,
  Tab,
  Card,
  useTheme,
  alpha,
  Chip,
} from '@mui/material';
import { Radio, Activity, TrendingUp, Wifi } from 'lucide-react';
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

const AccessPointDetail = () => {
  const theme = useTheme();
  const { apName } = useParams();
  const [selectedMetric, setSelectedMetric] = useState(0);

  const handleTabChange = (event, newValue) => {
    setSelectedMetric(newValue);
  };

  const currentMetric = METRICS[selectedMetric];
  const Icon = currentMetric.icon;

  return (
    <Box sx={{ width: '100%' }}>
      {/* Header */}
      <Box sx={{ mb: 3.2, display: 'flex', alignItems: 'center', gap: 1.6 }}>
        <Box
          sx={{
            width: 51,
            height: 51,
            borderRadius: '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            background: `linear-gradient(135deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.light} 100%)`,
            boxShadow: `0 6px 26px ${alpha(theme.palette.primary.main, 0.4)}`,
          }}
        >
          <Radio size={26} color="white" />
        </Box>
        <Box>
          <Typography 
            variant="h3" 
            sx={{ 
              fontWeight: 800,
              mb: 0.4,
              fontSize: '1.75rem',
              background: `linear-gradient(135deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.dark} 100%)`,
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
          >
            {apName ? apName.replace('ACCESS_POINT_', 'AP-') : 'Access Point'}
          </Typography>
          <Typography variant="body1" sx={{ color: 'text.secondary', fontWeight: 500, fontSize: '0.875rem' }}>
            Real-time Performance Metrics
          </Typography>
        </Box>
        <Chip
          label="LIVE"
          sx={{
            ml: 'auto',
            background: `linear-gradient(135deg, ${theme.palette.success.main} 0%, ${theme.palette.success.dark} 100%)`,
            color: 'white',
            fontWeight: 700,
            fontSize: '0.7rem',
            px: 1.6,
            py: 2,
          }}
        />
      </Box>

      {/* Graph Container with Tabs */}
      <Card
        elevation={0}
        sx={{
          backgroundColor: 'background.paper',
          border: 1,
          borderColor: 'divider',
          overflow: 'hidden',
          transition: 'all 0.4s',
          '&:hover': {
            borderColor: `${currentMetric.color}.main`,
          },
        }}
      >
        {/* Metric Tabs */}
        <Tabs
          value={selectedMetric}
          onChange={handleTabChange}
          variant="fullWidth"
          sx={{
            borderBottom: 1,
            borderColor: 'divider',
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
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2, flexDirection: 'column' }}>
                    <MetricIcon size={19} />
                    <Typography variant="body2" sx={{ fontWeight: 600, fontSize: '0.75rem' }}>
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
        <Box sx={{ p: 2.4 }}>
        {/* Graph Header */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.6, mb: 2.4 }}>
          <Box
            sx={{
              width: 45,
              height: 45,
              borderRadius: '13px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              background: `linear-gradient(135deg, ${theme.palette[currentMetric.color].main} 0%, ${theme.palette[currentMetric.color].light} 100%)`,
              boxShadow: `0 6px 19px ${alpha(theme.palette[currentMetric.color].main, 0.4)}`,
            }}
          >
            <Icon size={22} color="white" />
          </Box>
          <Box>
            <Typography variant="h5" sx={{ fontWeight: 800, fontSize: '1.125rem' }}>
              {currentMetric.label}
            </Typography>
            <Typography variant="caption" sx={{ color: 'text.secondary', fontWeight: 600, fontSize: '0.7rem' }}>
              Last 10 iterations • ~60 seconds window • Updates every 2s
            </Typography>
          </Box>
        </Box>

          {/* Real-time Graph */}
          <RealTimeGraph apName={apName} metric={currentMetric.id} />
        </Box>
      </Card>

      {/* Info Box */}
      <Box 
        sx={{ 
          mt: 2.4, 
          p: 2.4, 
          borderRadius: '10px',
          backgroundColor: 'action.hover',
          border: 1,
          borderColor: 'divider',
        }}
      >
        <Typography variant="body2" sx={{ color: 'text.secondary', lineHeight: 1.6, fontSize: '0.875rem' }}>
          <strong>How to read this graph:</strong> The X-axis shows time in seconds, where the right side (60s) represents the most recent data,
          and the left side (0s) shows data from 60 seconds ago. The graph automatically scrolls as new data arrives, similar to Windows Task Manager.
          Each point represents one iteration of the RRM algorithm, updating every 2-6 seconds.
        </Typography>
      </Box>

      {/* Latest Iteration Table */}
      <LatestIterationTable apName={apName} />

      {/* Clients Table */}
      <ClientsTable apName={apName} />
    </Box>
  );
};

export default AccessPointDetail;

