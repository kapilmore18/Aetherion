import React from 'react';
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
  alpha,
} from '@mui/material';
import { Users } from 'lucide-react';

// Dummy client data for each access point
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

const ClientsTable = ({ apName }) => {
  const theme = useTheme();
  const clients = CLIENT_DATA[apName] || [];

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
            backgroundColor: 'success.main',
            color: 'success.contrastText',
          }}
        >
          <Users size={19} />
        </Box>
        <Box>
          <Typography variant="h5" sx={{ fontWeight: 800, fontSize: '1.125rem' }}>
            Connected Clients
          </Typography>
          <Typography variant="body2" sx={{ color: 'text.secondary', fontWeight: 600, fontSize: '0.875rem' }}>
            {clients.length} active connection{clients.length !== 1 ? 's' : ''}
          </Typography>
        </Box>
      </Box>

      <Box sx={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
      {clients.length === 0 ? (
        <Box sx={{ textAlign: 'center', py: 3.2, flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <Typography variant="body1" color="text.secondary" sx={{ fontSize: '0.875rem' }}>
            No clients connected to this access point
          </Typography>
        </Box>
      ) : (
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
                  }}
                >
                  Client ID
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
                  RSSI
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
                  SNR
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
                  Uplink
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
                  Downlink
                </TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {clients.map((client) => (
                <TableRow
                  key={client.id}
                  sx={{
                    '&:hover': {
                      backgroundColor: 'action.hover',
                    },
                  }}
                >
                  <TableCell sx={{ fontSize: '0.76rem', fontWeight: 600, py: 1.2 }}>
                    {client.id}
                  </TableCell>
                  <TableCell sx={{ fontSize: '0.76rem', py: 1.2 }}>
                    <Box
                      component="span"
                      sx={{
                        px: 1.2,
                        py: 0.4,
                        borderRadius: '6px',
                        background:
                          client.rssi >= -60
                            ? alpha(theme.palette.success.main, 0.15)
                            : client.rssi >= -70
                            ? alpha(theme.palette.warning.main, 0.15)
                            : alpha(theme.palette.error.main, 0.15),
                        color:
                          client.rssi >= -60
                            ? theme.palette.success.main
                            : client.rssi >= -70
                            ? theme.palette.warning.main
                            : theme.palette.error.main,
                        fontWeight: 600,
                      }}
                    >
                      {client.rssi} dBm
                    </Box>
                  </TableCell>
                  <TableCell sx={{ fontSize: '0.76rem', py: 1.2 }}>
                    {client.snr} dB
                  </TableCell>
                  <TableCell sx={{ fontSize: '0.76rem', fontWeight: 600, py: 1.2 }}>
                    {client.uplink} Mbps
                  </TableCell>
                  <TableCell sx={{ fontSize: '0.76rem', fontWeight: 600, py: 1.2 }}>
                    {client.downlink} Mbps
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      </Box>
    </Card>
  );
};

export default ClientsTable;

