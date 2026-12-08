import { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Drawer,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Box,
  Typography,
  Divider,
  useTheme,
  alpha,
} from '@mui/material';
import { Home, Radio, BookOpen, FileText } from 'lucide-react';
import apiService from '../services/api';

const SIDEBAR_WIDTH = '15vw'; // 15% of viewport width (75% of original 20vw)

const Sidebar = () => {
  const theme = useTheme();
  const location = useLocation();
  const [latestIteration, setLatestIteration] = useState(0);

  useEffect(() => {
    const fetchAccessPoints = async () => {
      try {
        const data = await apiService.getAccessPoints();
        setLatestIteration(data.latest_iteration || 0);
      } catch (error) {
        console.error('Error fetching access points:', error);
      }
    };

    fetchAccessPoints();
    // Poll every 0.5 seconds for real-time updates
    const interval = setInterval(fetchAccessPoints, 500);
    return () => clearInterval(interval);
  }, []);

  const isActive = (path) => location.pathname === path;

  return (
    <Drawer
      variant="permanent"
      sx={{
        width: SIDEBAR_WIDTH,
        flexShrink: 0,
        [`& .MuiDrawer-paper`]: {
          width: SIDEBAR_WIDTH,
          boxSizing: 'border-box',
          backgroundColor: 'background.default',
          borderRight: `1px solid`,
          borderTop: 'none',
          borderColor: 'divider',
          zIndex: 1200,
          paddingTop: '70px',
        },
      }}
    >
      <List sx={{ px: 2, pt: 1 }}>
        {/* Home Link */}
        <ListItem disablePadding sx={{ mb: 1 }}>
          <ListItemButton
            component={Link}
            to="/"
            selected={isActive('/')}
            sx={{
              borderRadius: '12px',
              '&.Mui-selected': {
                backgroundColor: 'primary.main',
                color: 'primary.contrastText',
                '&:hover': {
                  backgroundColor: 'primary.dark',
                },
              },
            }}
          >
            <ListItemIcon sx={{ minWidth: 40, color: isActive('/') ? 'white' : theme.palette.primary.main }}>
              <Home size={20} />
            </ListItemIcon>
            <ListItemText 
              primary="Home" 
              primaryTypographyProps={{ 
                fontWeight: 700,
                fontSize: '0.95rem',
              }} 
            />
          </ListItemButton>
        </ListItem>

        <Divider sx={{ my: 2, borderColor: alpha(theme.palette.primary.main, 0.1) }} />

        {/* Access Points Tab */}
        <ListItem disablePadding sx={{ mb: 1 }}>
          <ListItemButton
            component={Link}
            to="/ap"
            selected={isActive('/ap') || location.pathname.startsWith('/ap/')}
            sx={{
              borderRadius: '12px',
              '&.Mui-selected': {
                backgroundColor: 'primary.main',
                color: 'primary.contrastText',
                '&:hover': {
                  backgroundColor: 'primary.dark',
                },
              },
            }}
          >
            <ListItemIcon sx={{ minWidth: 40, color: (isActive('/ap') || location.pathname.startsWith('/ap/')) ? 'white' : theme.palette.primary.main }}>
              <Radio size={20} />
            </ListItemIcon>
            <ListItemText 
              primary="Access Points" 
              secondary={latestIteration > 0 ? `Iter: ${latestIteration}` : null}
              primaryTypographyProps={{ 
                fontWeight: 700,
                fontSize: '0.95rem',
              }}
              secondaryTypographyProps={{
                fontSize: '0.75rem',
                sx: {
                  color: (isActive('/ap') || location.pathname.startsWith('/ap/')) 
                    ? 'primary.contrastText' 
                    : 'text.secondary',
                },
              }}
            />
          </ListItemButton>
        </ListItem>

        {/* SLO Catalog Tab */}
        <ListItem disablePadding sx={{ mb: 1 }}>
          <ListItemButton
            component={Link}
            to="/slo-catalog"
            selected={isActive('/slo-catalog')}
            sx={{
              borderRadius: '12px',
              '&.Mui-selected': {
                backgroundColor: 'primary.main',
                color: 'primary.contrastText',
                '&:hover': {
                  backgroundColor: 'primary.dark',
                },
              },
            }}
          >
            <ListItemIcon sx={{ minWidth: 40, color: isActive('/slo-catalog') ? 'white' : theme.palette.primary.main }}>
              <BookOpen size={20} />
            </ListItemIcon>
            <ListItemText 
              primary="SLO Catalog" 
              primaryTypographyProps={{ 
                fontWeight: 700,
                fontSize: '0.95rem',
              }}
            />
          </ListItemButton>
        </ListItem>

        {/* System Log Tab */}
        <ListItem disablePadding sx={{ mb: 1 }}>
          <ListItemButton
            component={Link}
            to="/system-log"
            selected={isActive('/system-log')}
            sx={{
              borderRadius: '12px',
              '&.Mui-selected': {
                backgroundColor: 'primary.main',
                color: 'primary.contrastText',
                '&:hover': {
                  backgroundColor: 'primary.dark',
                },
              },
            }}
          >
            <ListItemIcon sx={{ minWidth: 40, color: isActive('/system-log') ? 'white' : theme.palette.primary.main }}>
              <FileText size={20} />
            </ListItemIcon>
            <ListItemText 
              primary="System Log" 
              primaryTypographyProps={{ 
                fontWeight: 700,
                fontSize: '0.95rem',
              }}
            />
          </ListItemButton>
        </ListItem>
      </List>

      {/* Footer */}
      <Box sx={{ mt: 'auto', p: 3, pt: 2 }}>
        <Divider sx={{ mb: 2 }} />
        <Typography variant="caption" sx={{ color: 'text.secondary', display: 'block', textAlign: 'center', lineHeight: 1.5 }}>
          Arista Networks
          <br />
          Inter IIT Tech Meet 14.0
        </Typography>
      </Box>
    </Drawer>
  );
};

export default Sidebar;
export { SIDEBAR_WIDTH };

