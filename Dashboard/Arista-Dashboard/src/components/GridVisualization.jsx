import { Box, Typography, useTheme, Card, Fade } from '@mui/material';
import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import apiService from '../services/api';

// Conceptual grid size for coordinate mapping (300x300)
const CONCEPTUAL_GRID_SIZE = 300;

const GridVisualization = ({ apLocations, selectedAPs = [] }) => {
  const theme = useTheme();
  const navigate = useNavigate();
  const [hoveredAP, setHoveredAP] = useState(null);
  const [accessPointsList, setAccessPointsList] = useState([]);

  // Fetch access points list to match with correct format
  useEffect(() => {
    const fetchAccessPoints = async () => {
      try {
        const data = await apiService.getAccessPoints();
        setAccessPointsList(data.access_points || []);
      } catch (error) {
        console.error('Error fetching access points:', error);
      }
    };
    fetchAccessPoints();
  }, []);

  const findMatchingAPName = (csvApName) => {
    if (!csvApName || accessPointsList.length === 0) return csvApName;
    const normalized = csvApName.toUpperCase();
    const match = accessPointsList.find(ap => ap.toUpperCase() === normalized);
    return match || csvApName;
  };

  const normalizeAPName = (name) => {
    if (!name) return '';
    return name.toUpperCase().trim();
  };

  // Safe checks for locations
  const validLocations = (apLocations || []).filter(loc => 
    loc.x !== null && loc.x !== undefined && !isNaN(loc.x) &&
    loc.y !== null && loc.y !== undefined && !isNaN(loc.y)
  );

  // Early return if no locations
  if (validLocations.length === 0) {
    return (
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
          boxShadow: '0px 4px 12px rgba(80, 85, 196, 0.15), 0px 2px 6px rgba(80, 85, 196, 0.10)',
          minHeight: 0,
        }}
      >
        <Typography
          variant="body2"
          sx={{
            color: 'text.secondary',
            fontSize: '0.875rem',
          }}
        >
          No access point locations available
        </Typography>
      </Box>
    );
  }

  return (
    <Box
      sx={{
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        bgcolor: 'background.paper',
        border: 'none',
        borderRadius: '16px',
        p: 1.5,
        boxShadow: '0px 4px 12px rgba(80, 85, 196, 0.15), 0px 2px 6px rgba(80, 85, 196, 0.10)',
        minHeight: 0,
        overflow: 'hidden',
      }}
    >
      {/* Header */}
      <Box
        sx={{
          mb: 1,
          flexShrink: 0,
        }}
      >
        <Typography
          variant="h6"
          sx={{
            fontWeight: 600,
            mb: 0.5,
            color: 'text.primary',
            fontSize: '0.9rem',
          }}
        >
          Access Point Locations
        </Typography>
      </Box>

      {/* Grid Container */}
      <Box
        sx={{
          flex: 1,
          position: 'relative',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          minHeight: 0,
          overflow: 'hidden',
        }}
      >
        {/* The Square Grid System - fits container, represents 300x300 abstract space */}
        <Box
          sx={{
            position: 'relative',
            width: '100%',
            height: '100%',
            maxWidth: '100%',
            maxHeight: '100%',
            bgcolor: 'background.default',
            border: 1,
            borderColor: 'divider',
            borderRadius: 1,
            boxShadow: theme.shadows[2],
          }}
        >
          {/* Y-axis tick marks */}
          {[0, 50, 100, 150, 200, 250, 300].map((tick) => {
            if (tick > CONCEPTUAL_GRID_SIZE) return null;
            return (
              <Box
                key={`y-${tick}`}
                sx={{
                  position: 'absolute',
                  left: -16,
                  top: `${(tick / CONCEPTUAL_GRID_SIZE) * 100}%`,
                  transform: 'translateY(-50%)',
                }}
              >
                <Box
                  sx={{
                    width: 18,
                    height: 3,
                    bgcolor: theme.palette.primary.dark,
                    borderRadius: 1.5,
                    boxShadow: `0 2px 4px ${theme.palette.primary.main}80, 0 0 2px ${theme.palette.primary.main}40`,
                  }}
                />
              </Box>
            );
          })}

          {/* X-axis tick marks */}
          {[0, 50, 100, 150, 200, 250, 300].map((tick) => {
            if (tick > CONCEPTUAL_GRID_SIZE) return null;
            return (
              <Box
                key={`x-${tick}`}
                sx={{
                  position: 'absolute',
                  left: `${(tick / CONCEPTUAL_GRID_SIZE) * 100}%`,
                  bottom: -16,
                  transform: 'translateX(-50%)',
                }}
              >
                <Box
                  sx={{
                    width: 3,
                    height: 18,
                    bgcolor: theme.palette.primary.dark,
                    borderRadius: 1.5,
                    boxShadow: `0 2px 4px ${theme.palette.primary.main}80, 0 0 2px ${theme.palette.primary.main}40`,
                  }}
                />
              </Box>
            );
          })}

          {/* Access Points */}
          {validLocations.map((location) => {
            // Scale coordinates to percentage based on conceptual 300×300 grid
            const x = `${(location.x / CONCEPTUAL_GRID_SIZE) * 100}%`;
            const y = `${(location.y / CONCEPTUAL_GRID_SIZE) * 100}%`;
            const isHovered = hoveredAP === location.ap_name;
            const isSelected = selectedAPs.some(ap => normalizeAPName(ap) === normalizeAPName(location.ap_name));

            return (
              <Box
                key={location.ap_name}
                sx={{
                  position: 'absolute',
                  left: x,
                  top: y,
                  transform: 'translate(-50%, -50%)',
                  zIndex: isHovered ? 100 : (isSelected ? 10 : 5),
                  cursor: 'pointer',
                }}
                onMouseEnter={() => setHoveredAP(location.ap_name)}
                onMouseLeave={() => setHoveredAP(null)}
                onClick={() => navigate(`/ap/${findMatchingAPName(location.ap_name)}`)}
              >
                {/* Router Image */}
                <Box
                  sx={{
                    width: 20,
                    height: 20,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    transition: 'all 0.2s ease',
                    filter: isHovered ? 'drop-shadow(0 2px 4px rgba(0,0,0,0.3))' : 'drop-shadow(0 1px 2px rgba(0,0,0,0.2))',
                    transform: isHovered ? 'scale(1.2)' : 'scale(1)',
                  }}
                >
                  <img
                    src="/router_image.svg"
                    alt={location.ap_name}
                    style={{
                      width: '100%',
                      height: '100%',
                      objectFit: 'contain',
                      pointerEvents: 'none',
                    }}
                  />
                </Box>

                {/* Hover Card */}
                <Fade in={isHovered} timeout={200}>
                  <Card
                    elevation={6}
                    sx={{
                      position: 'absolute',
                      bottom: '100%',
                      left: '50%',
                      transform: 'translateX(-50%)',
                      mb: 0.75,
                      minWidth: 140,
                      p: 1,
                      bgcolor: 'background.paper',
                      border: 1,
                      borderColor: 'divider',
                      borderRadius: 1,
                      boxShadow: theme.shadows[8],
                      pointerEvents: 'none',
                    }}
                  >
                    <Typography
                      variant="subtitle2"
                      sx={{
                        fontWeight: 700,
                        color: 'text.primary',
                        mb: 0.25,
                        fontSize: '0.75rem',
                      }}
                    >
                      {location.ap_name.replace('Access_Point_', 'AP-')}
                    </Typography>
                    <Typography
                      variant="caption"
                      sx={{
                        color: 'text.secondary',
                        fontSize: '0.65rem',
                        display: 'block',
                      }}
                    >
                      X: {location.x.toFixed(1)}, Y: {location.y.toFixed(1)}
                    </Typography>
                    {location.z !== undefined && location.z !== null && (
                      <Typography
                        variant="caption"
                        sx={{
                          color: 'text.secondary',
                          fontSize: '0.65rem',
                          display: 'block',
                        }}
                      >
                        Z: {location.z}
                      </Typography>
                    )}
                  </Card>
                </Fade>
              </Box>
            );
          })}
        </Box>
      </Box>
    </Box>
  );
};

export default GridVisualization;

