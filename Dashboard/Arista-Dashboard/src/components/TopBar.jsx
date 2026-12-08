import { useState } from 'react';
import {
  Box,
  Avatar,
  Badge,
  Menu,
  MenuItem,
  ListItemIcon,
  ListItemText,
  Divider,
  Switch,
  Typography,
  styled,
  useTheme,
} from '@mui/material';
import { LogOut, Moon, Sun } from 'lucide-react';
import { useColorScheme } from '@mui/material/styles';
import nameLogo from '../assets/name.png';
import appLogo from '../assets/logo.png';

const StyledBadge = styled(Badge)(({ theme }) => ({
  '& .MuiBadge-badge': {
    backgroundColor: '#44b700',
    color: '#44b700',
    boxShadow: `0 0 0 2px ${theme.palette.background.paper}`,
    '&::after': {
      position: 'absolute',
      top: 0,
      left: 0,
      width: '100%',
      height: '100%',
      borderRadius: '50%',
      animation: 'ripple 1.2s infinite ease-in-out',
      border: '1px solid currentColor',
      content: '""',
    },
  },
  '@keyframes ripple': {
    '0%': {
      transform: 'scale(.8)',
      opacity: 1,
    },
    '100%': {
      transform: 'scale(2.4)',
      opacity: 0,
    },
  },
}));

const TopBar = () => {
  const [anchorEl, setAnchorEl] = useState(null);
  const open = Boolean(anchorEl);
  const { mode, setMode } = useColorScheme();
  const theme = useTheme();

  // Hardcoded user data
  const user = {
    name: 'Admin',
    email: 'admin@gmail.com',
  };

  const handleAvatarClick = (event) => {
    setAnchorEl(event.currentTarget);
  };

  const handleClose = () => {
    setAnchorEl(null);
  };

  const handleThemeToggle = () => {
    setMode(mode === 'dark' ? 'light' : 'dark');
  };

  const handleLogout = () => {
    handleClose();
    // Add logout logic here if needed
    console.log('Logout clicked');
  };

  // Generate avatar URL
  const getAvatarUrl = () => {
    const identifier = user?.name || 'Admin';
    return `https://avatar.iran.liara.run/public/boy?username=${encodeURIComponent(
      identifier
    )}&size=32`;
  };

  return (
    <Box
      sx={{
        padding: { xs: '8px 16px', md: '8px 24px' },
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        position: 'sticky',
        top: 0,
        zIndex: 1300,
        bgcolor: 'background.paper',
        boxShadow: theme.palette.mode === 'dark' 
          ? '0 4px 20px rgba(0, 0, 0, 0.3)' 
          : '0 4px 20px rgba(0, 0, 0, 0.08)',
        borderRadius: '0 0 12px 12px',
        mx: { xs: 1, md: 2 },
        mb: 1,
      }}
    >
      {/* Left Section - Logo and Name */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          gap: 1.5,
        }}
      >
        <img
          src={appLogo}
          alt="Logo"
          style={{
            height: '38px',
            width: 'auto',
            objectFit: 'contain',
          }}
        />
        <img
          src={nameLogo}
          alt="AETHERION"
          style={{
            height: '34px',
            width: 'auto',
            objectFit: 'contain',
          }}
        />
      </Box>
    </Box>
  );
};

export default TopBar;

