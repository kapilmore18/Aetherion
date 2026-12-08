import { useState, useEffect } from 'react';
import {
  Box,
  Typography,
  Card,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Chip,
  useTheme,
  TextField,
  InputAdornment,
} from '@mui/material';
import { Search, FileText } from 'lucide-react';

// Mock system log data
const generateMockLogs = () => {
  const levels = ['INFO', 'WARNING', 'ERROR', 'DEBUG'];
  const messages = [
    'Access point connection established',
    'Client authentication successful',
    'Network configuration updated',
    'Throughput threshold exceeded',
    'Connection timeout detected',
    'SLO violation detected',
    'System health check completed',
    'Data synchronization in progress',
  ];
  
  const logs = [];
  const now = new Date();
  
  for (let i = 0; i < 50; i++) {
    const timestamp = new Date(now.getTime() - i * 60000); // 1 minute intervals
    const level = levels[Math.floor(Math.random() * levels.length)];
    const message = messages[Math.floor(Math.random() * messages.length)];
    
    logs.push({
      id: i + 1,
      timestamp: timestamp.toISOString(),
      level,
      message: `${message} - AP${Math.floor(Math.random() * 4) + 1}`,
      source: `ap-${Math.floor(Math.random() * 4) + 1}`,
    });
  }
  
  return logs;
};

const SystemLog = () => {
  const theme = useTheme();
  const [logs, setLogs] = useState([]);
  const [filteredLogs, setFilteredLogs] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [levelFilter, setLevelFilter] = useState('ALL');

  useEffect(() => {
    const mockLogs = generateMockLogs();
    setLogs(mockLogs);
    setFilteredLogs(mockLogs);
  }, []);

  useEffect(() => {
    let filtered = logs;

    if (searchTerm) {
      filtered = filtered.filter(
        (log) =>
          log.message.toLowerCase().includes(searchTerm.toLowerCase()) ||
          log.source.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }

    if (levelFilter !== 'ALL') {
      filtered = filtered.filter((log) => log.level === levelFilter);
    }

    setFilteredLogs(filtered);
  }, [searchTerm, levelFilter, logs]);

  const getLevelColor = (level) => {
    switch (level) {
      case 'ERROR':
        return 'error';
      case 'WARNING':
        return 'warning';
      case 'INFO':
        return 'info';
      case 'DEBUG':
        return 'default';
      default:
        return 'default';
    }
  };

  const formatTimestamp = (timestamp) => {
    const date = new Date(timestamp);
    return date.toLocaleString('en-US', {
      month: 'short',
      day: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  };

  return (
    <Box sx={{ p: 4, height: '100%', overflow: 'auto' }}>
      {/* Header */}
      <Box sx={{ mb: 4 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 2 }}>
          <FileText size={32} color={theme.palette.primary.main} />
          <Typography variant="h4" sx={{ fontWeight: 700, color: 'text.primary' }}>
            System Log
          </Typography>
        </Box>
        <Typography variant="body2" sx={{ color: 'text.secondary', ml: 5 }}>
          Monitor system events and activities
        </Typography>
      </Box>

      {/* Filters */}
      <Card
        elevation={0}
        sx={{
          p: 3,
          mb: 3,
          backgroundColor: 'background.paper',
          borderRadius: '12px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
        }}
      >
        <Box sx={{ display: 'flex', gap: 2, alignItems: 'center', flexWrap: 'wrap' }}>
          <TextField
            placeholder="Search logs..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            size="small"
            sx={{ flexGrow: 1, minWidth: 300 }}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <Search size={20} />
                </InputAdornment>
              ),
            }}
          />
          <Box sx={{ display: 'flex', gap: 1 }}>
            {['ALL', 'INFO', 'WARNING', 'ERROR', 'DEBUG'].map((level) => (
              <Chip
                key={level}
                label={level}
                onClick={() => setLevelFilter(level)}
                color={levelFilter === level ? 'primary' : 'default'}
                variant={levelFilter === level ? 'filled' : 'outlined'}
                sx={{ cursor: 'pointer' }}
              />
            ))}
          </Box>
        </Box>
      </Card>

      {/* Logs Table */}
      <Card
        elevation={0}
        sx={{
          backgroundColor: 'background.paper',
          borderRadius: '12px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
          overflow: 'hidden',
        }}
      >
        <TableContainer>
          <Table>
            <TableHead>
              <TableRow sx={{ backgroundColor: 'grey.50' }}>
                <TableCell sx={{ fontWeight: 700, fontSize: '0.875rem' }}>Timestamp</TableCell>
                <TableCell sx={{ fontWeight: 700, fontSize: '0.875rem' }}>Level</TableCell>
                <TableCell sx={{ fontWeight: 700, fontSize: '0.875rem' }}>Source</TableCell>
                <TableCell sx={{ fontWeight: 700, fontSize: '0.875rem' }}>Message</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {filteredLogs.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} align="center" sx={{ py: 4 }}>
                    <Typography variant="body2" color="text.secondary">
                      No logs found
                    </Typography>
                  </TableCell>
                </TableRow>
              ) : (
                filteredLogs.map((log) => (
                  <TableRow key={log.id} hover>
                    <TableCell sx={{ fontSize: '0.875rem' }}>
                      {formatTimestamp(log.timestamp)}
                    </TableCell>
                    <TableCell>
                      <Chip
                        label={log.level}
                        color={getLevelColor(log.level)}
                        size="small"
                        sx={{ fontWeight: 600 }}
                      />
                    </TableCell>
                    <TableCell sx={{ fontSize: '0.875rem', fontFamily: 'monospace' }}>
                      {log.source}
                    </TableCell>
                    <TableCell sx={{ fontSize: '0.875rem' }}>{log.message}</TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </TableContainer>
      </Card>
    </Box>
  );
};

export default SystemLog;

