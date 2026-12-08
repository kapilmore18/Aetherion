import { useState, useEffect, useRef } from 'react';
import { useTheme, alpha, Box, Typography, CircularProgress } from '@mui/material';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';
import apiService from '../services/api';

const METRIC_LABELS = {
  median_downlink_throughput_edge: 'Median Downlink Throughput (Edge)',
  p50_throughput: 'P50 Throughput',
  p95_retry_rate: 'P95 Retry Rate',
  uplink_per_p95: 'Uplink PER P95',
  uplink_mcs_p50: 'Uplink MCS P50',
  downlink_mcs_p50: 'Downlink MCS P50',
};

const METRIC_UNITS = {
  median_downlink_throughput_edge: 'Mbps',
  p50_throughput: 'Mbps',
  p95_retry_rate: '%',
  uplink_per_p95: '%',
  uplink_mcs_p50: 'MCS',
  downlink_mcs_p50: 'MCS',
};

const RealTimeGraph = ({ apName, metric }) => {
  const theme = useTheme();
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const dataRef = useRef([]);
  const maxDataPoints = 11; // Last 11 iterations (60 seconds)

  useEffect(() => {
    let isSubscribed = true;

    const fetchData = async () => {
      try {
        const response = await apiService.getAPData(apName);
        
        if (!isSubscribed) return;

        if (response.data && response.data.length > 0) {
          // Data is already limited to last 11 iterations by backend
          // and sorted by iteration (oldest first)
          const iterations = response.data;
          
          // Transform data for graph
          // Map each iteration to its time position
          // Last (newest) iteration -> t=0 (rightmost)
          // 2nd last -> t=6
          // 3rd last -> t=12
          // etc.
          const graphData = iterations.map((row, index) => {
            // Calculate time value in reverse
            // index 0 (oldest) -> furthest from 0
            // last index (newest) -> at 0
            const reversedIndex = iterations.length - 1 - index;
            const timeValue = reversedIndex * 6; // 6 seconds between points
            
            return {
              time: timeValue,
              value: parseFloat(row[metric]) || 0,
              iteration: row.iteration,
              timestamp: row.timestamp,
              accepted: row.accepted,
              reason: row.reason,
            };
          });

          dataRef.current = graphData;
          setData(graphData);
          setLoading(false);
          setError(null);
        } else {
          if (dataRef.current.length === 0) {
            setLoading(false);
            setError('No data available');
          }
        }
      } catch (err) {
        console.error('Error fetching data:', err);
        if (dataRef.current.length === 0) {
          setError('Failed to load data');
          setLoading(false);
        }
      }
    };

    // Initial fetch
    fetchData();

    // Poll every 0.5 seconds for real-time updates
    const interval = setInterval(fetchData, 500);

    return () => {
      isSubscribed = false;
      clearInterval(interval);
    };
  }, [apName, metric]);

  // Custom tooltip
  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload;
      return (
        <Box
          sx={{
            backgroundColor: 'background.paper',
            border: 1,
            borderColor: 'divider',
            borderRadius: '8px',
            p: 2,
          }}
        >
          <Typography variant="body2" sx={{ fontWeight: 700, color: 'text.primary', mb: 1 }}>
            {data.time === 0 ? 'Now' : `${data.time}s ago`}
          </Typography>
          <Typography variant="body2" sx={{ color: 'text.secondary' }}>
            Value: <strong>{data.value.toFixed(5)}</strong> {METRIC_UNITS[metric]}
          </Typography>
          <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', mt: 0.5 }}>
            Iteration: {data.iteration}
          </Typography>
          {data.reason && (
            <Typography variant="caption" sx={{ color: data.accepted ? 'success.main' : 'error.main', display: 'block' }}>
              {data.reason}
            </Typography>
          )}
        </Box>
      );
    }
    return null;
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: 256 }}>
        <CircularProgress />
      </Box>
    );
  }

  if (error && data.length === 0) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: 256, flexDirection: 'column', gap: 1.6 }}>
        <Typography variant="h6" color="error">
          {error}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Make sure the backend services are running
        </Typography>
      </Box>
    );
  }

  // Calculate Y-axis domain for auto-scaling
  const values = data.map(d => d.value);
  const minValue = Math.min(...values);
  const maxValue = Math.max(...values);
  const padding = (maxValue - minValue) * 0.1 || 0.1;
  const yDomain = [
    Math.max(0, minValue - padding),
    maxValue + padding
  ];

  return (
    <Box>
      <Box sx={{ mb: 1.6, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '1rem' }}>
          {METRIC_LABELS[metric]}
        </Typography>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.6 }}>
          <Box
            sx={{
              width: 10,
              height: 10,
              borderRadius: '50%',
              bgcolor: 'success.main',
              animation: 'pulse 2s infinite',
              '@keyframes pulse': {
                '0%, 100%': { opacity: 1 },
                '50%': { opacity: 0.5 },
              },
            }}
          />
          <Typography variant="caption" sx={{ color: 'text.secondary', fontWeight: 600, fontSize: '0.7rem' }}>
            Live • {data.length} points
          </Typography>
        </Box>
      </Box>

      <ResponsiveContainer width="100%" height={256}>
        <AreaChart
          data={data}
          margin={{ top: 10, right: 30, left: 20, bottom: 30 }}
        >
          <defs>
            <linearGradient id={`areaGradient-${metric}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={theme.palette.primary.main} stopOpacity={0.4} />
              <stop offset="100%" stopColor={theme.palette.primary.main} stopOpacity={0.05} />
            </linearGradient>
          </defs>
          
          <CartesianGrid
            strokeDasharray="3 3"
            stroke={alpha(theme.palette.divider, 0.3)}
            vertical={false}
          />
          
          <XAxis
            dataKey="time"
            type="number"
            domain={[0, 60]}
            ticks={[60, 54, 48, 42, 36, 30, 24, 18, 12, 6, 0]}
            reversed={true}
            label={{
              value: '← Time (seconds)',
              position: 'bottom',
              offset: 0,
              style: {
                fill: theme.palette.text.secondary,
                fontWeight: 600,
                fontSize: 12,
              },
            }}
            tick={{
              fill: theme.palette.text.secondary,
              fontSize: 11,
            }}
            stroke={alpha(theme.palette.divider, 0.5)}
          />
          
          <YAxis
            domain={yDomain}
            label={{
              value: METRIC_UNITS[metric],
              angle: -90,
              position: 'insideLeft',
              style: {
                fill: theme.palette.text.secondary,
                fontWeight: 600,
                fontSize: 12,
              },
            }}
            tick={{
              fill: theme.palette.text.secondary,
              fontSize: 11,
            }}
            stroke={alpha(theme.palette.divider, 0.5)}
          />
          
          <Tooltip content={<CustomTooltip />} />
          
          <ReferenceLine
            x={0}
            stroke={theme.palette.success.main}
            strokeDasharray="3 3"
            strokeWidth={2}
            label={{
              value: 'Now',
              position: 'top',
              fill: theme.palette.success.main,
              fontSize: 11,
              fontWeight: 700,
            }}
          />
          
          <Area
            type="linear"
            dataKey="value"
            stroke={theme.palette.primary.main}
            strokeWidth={2}
            fill={`url(#areaGradient-${metric})`}
            dot={false}
            activeDot={{
              r: 5,
              fill: theme.palette.primary.main,
              stroke: theme.palette.common.white,
              strokeWidth: 2,
            }}
            isAnimationActive={true}
            animationDuration={300}
            animationEasing="linear"
          />
        </AreaChart>
      </ResponsiveContainer>

      <Box sx={{ mt: 1.6, display: 'flex', justifyContent: 'center', gap: 12.2 }}>
        <Box sx={{ textAlign: 'center' }}>
          <Typography variant="caption" sx={{ color: 'text.secondary', fontWeight: 600, display: 'block', fontSize: '0.7rem' }}>
            Current
          </Typography>
          <Typography variant="h6" sx={{ fontWeight: 700, color: 'primary.main', fontSize: '0.6rem' }}>
            {data.length > 0 ? data[data.length - 1].value.toFixed(5) : '—'}
          </Typography>
        </Box>
        <Box sx={{ textAlign: 'center' }}>
          <Typography variant="caption" sx={{ color: 'text.secondary', fontWeight: 600, display: 'block', fontSize: '0.7rem' }}>
            Average
          </Typography>
          <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '0.6rem' }}>
            {data.length > 0 ? (data.reduce((acc, d) => acc + d.value, 0) / data.length).toFixed(5) : '—'}
          </Typography>
        </Box>
        <Box sx={{ textAlign: 'center' }}>
          <Typography variant="caption" sx={{ color: 'text.secondary', fontWeight: 600, display: 'block', fontSize: '0.7rem' }}>
            Range
          </Typography>
          <Typography variant="h6" sx={{ fontWeight: 700, fontSize: '0.6rem' }}>
            {data.length > 0 ? `${minValue.toFixed(5)} - ${maxValue.toFixed(5)}` : '—'}
          </Typography>
        </Box>
      </Box>
    </Box>
  );
};

export default RealTimeGraph;

