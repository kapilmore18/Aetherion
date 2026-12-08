import { useState, useEffect, useRef } from 'react';
import {
  Box,
  Typography,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Card,
  useTheme,
  CircularProgress,
  Chip,
} from '@mui/material';
import { Database } from 'lucide-react';
import apiService from '../services/api';

const LatestIterationTable = ({ apName }) => {
  const theme = useTheme();
  const [latestData, setLatestData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const dataRef = useRef(null);

  useEffect(() => {
    let isSubscribed = true;

    const fetchData = async () => {
      try {
        const response = await apiService.getAPData(apName);
        
        if (!isSubscribed) return;

        if (response.data && response.data.length > 0) {
          // Get the latest iteration (last item in the array)
          const latest = response.data[response.data.length - 1];
          dataRef.current = latest;
          setLatestData(latest);
          setLoading(false);
          setError(null);
        } else {
          if (dataRef.current === null) {
            setLoading(false);
            setError('No data available');
          }
        }
      } catch (err) {
        console.error('Error fetching data:', err);
        if (dataRef.current === null) {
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
  }, [apName]);

  // Define column order and labels
  const columnConfig = [
    { key: 'iteration', label: 'Iteration' },
    { key: 'timestamp', label: 'Timestamp' },
    { key: 'num_applications', label: 'Num Applications' },
    { key: 'tx_power', label: 'TX Power' },
    { key: 'chan_width', label: 'Channel Width' },
    { key: 'utility', label: 'Utility' },
    { key: 'reward', label: 'Reward' },
    { key: 'slo_violation', label: 'SLO Violation' },
    { key: 'reason', label: 'Reason' },
    { key: 'accepted', label: 'Accepted' },
    { key: 'guardrail_block', label: 'Guardrail Block' },
    { key: 'median_downlink_throughput_edge', label: 'Median Downlink Throughput Edge' },
    { key: 'p50_throughput', label: 'P50 Throughput' },
    { key: 'p95_retry_rate', label: 'P95 Retry Rate' },
    { key: 'uplink_per_p95', label: 'Uplink PER P95' },
    { key: 'uplink_mcs_p50', label: 'Uplink MCS P50' },
    { key: 'downlink_mcs_p50', label: 'Downlink MCS P50' },
    { key: 'ack_variance', label: 'ACK Variance' },
    { key: 'drop_rate', label: 'Drop Rate' },
  ];

  const formatValue = (key, value) => {
    if (value === null || value === undefined) return '—';
    
    // Format boolean values
    if (typeof value === 'boolean') {
      return value ? 'Yes' : 'No';
    }
    
    // Format numeric values
    if (typeof value === 'number') {
      // For integer fields
      if (['iteration', 'num_applications', 'tx_power', 'chan_width', 'slo_violation', 'accepted', 'guardrail_block'].includes(key)) {
        return value.toString();
      }
      // For decimal fields, show 5 decimal places
      return value.toFixed(5);
    }
    
    // Format timestamp
    if (key === 'timestamp' && typeof value === 'number') {
      return new Date(value * 1000).toLocaleString();
    }
    
    return String(value);
  };

  if (loading) {
    return (
      <Card
        elevation={0}
        sx={{
          backgroundColor: 'background.paper',
          border: 1,
          borderColor: 'divider',
          p: 2.4,
          mt: 2.4,
        }}
      >
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 3.2 }}>
          <CircularProgress size={24} />
        </Box>
      </Card>
    );
  }

  if (error && !latestData) {
    return (
      <Card
        elevation={0}
        sx={{
          backgroundColor: 'background.paper',
          border: 1,
          borderColor: 'divider',
          p: 2.4,
          mt: 2.4,
        }}
      >
        <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', py: 3.2, flexDirection: 'column', gap: 1.6 }}>
          <Typography variant="h6" color="error" sx={{ fontSize: '1rem' }}>
            {error}
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ fontSize: '0.875rem' }}>
            Make sure the backend services are running
          </Typography>
        </Box>
      </Card>
    );
  }

  if (!latestData) {
    return null;
  }

  return (
    <Card
      elevation={0}
      sx={{
        backgroundColor: 'background.paper',
        border: 1,
        borderColor: 'divider',
        p: 2.4,
        borderRadius: '16px',
        boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
        height: '100%',
        maxHeight: '600px',
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.6, mb: 2.4 }}>
        <Box
          sx={{
            width: 38,
            height: 38,
            borderRadius: '10px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: 'info.main',
            color: 'info.contrastText',
          }}
        >
          <Database size={19} />
        </Box>
        <Box sx={{ flexGrow: 1 }}>
          <Typography variant="h5" sx={{ fontWeight: 800, fontSize: '1.125rem' }}>
            Latest Iteration Data
          </Typography>
          <Typography variant="body2" sx={{ color: 'text.secondary', fontWeight: 600, fontSize: '0.875rem' }}>
            Iteration {latestData.iteration} • Real-time updates
          </Typography>
        </Box>
        <Chip
          label="LIVE"
          size="small"
          sx={{
            background: `linear-gradient(135deg, ${theme.palette.success.main} 0%, ${theme.palette.success.dark} 100%)`,
            color: 'white',
            fontWeight: 700,
            fontSize: '0.7rem',
            px: 1.2,
            py: 1.6,
          }}
        />
      </Box>

      <TableContainer
        sx={{
          backgroundColor: 'background.paper',
          border: 1,
          borderColor: 'divider',
          borderRadius: '10px',
          overflow: 'hidden',
          flex: 1,
          overflowY: 'auto',
          minHeight: 0,
          maxHeight: '100%',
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
        <Table>
          <TableHead>
            <TableRow
              sx={{
                backgroundColor: 'action.hover',
              }}
            >
              <TableCell
                sx={{
                  fontWeight: 700,
                  fontSize: '0.64rem',
                  textTransform: 'uppercase',
                  letterSpacing: '0.05em',
                  color: 'text.secondary',
                  py: 1.2,
                  minWidth: 120,
                }}
              >
                Field
              </TableCell>
              <TableCell
                sx={{
                  fontWeight: 700,
                  fontSize: '0.64rem',
                  textTransform: 'uppercase',
                  letterSpacing: '0.05em',
                  color: 'text.secondary',
                  py: 1.2,
                }}
              >
                Value
              </TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {columnConfig.map((column) => {
              const value = latestData[column.key];
              const formattedValue = formatValue(column.key, value);
              
              // Special styling for certain fields
              const isAccepted = column.key === 'accepted' && value === 1;
              const isRejected = column.key === 'accepted' && value === 0;
              
              return (
                <TableRow
                  key={column.key}
                  sx={{
                    '&:hover': {
                      backgroundColor: 'action.hover',
                    },
                    ...(isAccepted && {
                      backgroundColor: theme.palette.mode === 'dark' 
                        ? 'rgba(76, 175, 80, 0.1)' 
                        : 'rgba(76, 175, 80, 0.05)',
                    }),
                    ...(isRejected && {
                      backgroundColor: theme.palette.mode === 'dark' 
                        ? 'rgba(244, 67, 54, 0.1)' 
                        : 'rgba(244, 67, 54, 0.05)',
                    }),
                  }}
                >
                  <TableCell 
                    sx={{ 
                      fontSize: '0.76rem', 
                      fontWeight: 600,
                      py: 1.2,
                    }}
                  >
                    {column.label}
                  </TableCell>
                  <TableCell 
                    sx={{ 
                      fontSize: '0.76rem',
                      py: 1.2,
                      ...(isAccepted && { color: 'success.main', fontWeight: 600 }),
                      ...(isRejected && { color: 'error.main', fontWeight: 600 }),
                    }}
                  >
                    {formattedValue}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </TableContainer>
    </Card>
  );
};

export default LatestIterationTable;

