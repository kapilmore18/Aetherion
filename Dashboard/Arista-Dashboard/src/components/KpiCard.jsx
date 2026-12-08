import { Box, Card, Typography, useTheme } from '@mui/material';

const KpiCard = ({ title, value, description, icon: Icon, onClick, isSelected, color = 'primary' }) => {
  const theme = useTheme();

  return (
    <Card
      elevation={0}
      onClick={onClick}
      sx={{
        p: 2.5,
        backgroundColor: 'background.paper',
        border: 2,
        borderColor: isSelected ? `${color}.main` : 'divider',
        borderRadius: 2,
        cursor: 'pointer',
        transition: 'all 0.3s ease',
        '&:hover': {
          borderColor: `${color}.main`,
          transform: 'translateY(-2px)',
          boxShadow: `0 4px 12px ${theme.palette[color].main}20`,
        },
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 2 }}>
        <Box
          sx={{
            width: 48,
            height: 48,
            borderRadius: '12px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: isSelected 
              ? `${color}.main` 
              : `${color}.main` + '15',
            transition: 'all 0.3s ease',
          }}
        >
          <Icon 
            size={24} 
            style={{ 
              color: isSelected 
                ? theme.palette[color].contrastText 
                : theme.palette[color].main 
            }} 
          />
        </Box>
        <Box sx={{ flex: 1 }}>
          <Typography
            variant="body2"
            sx={{
              color: 'text.secondary',
              fontSize: '0.75rem',
              fontWeight: 600,
              mb: 0.5,
              textTransform: 'uppercase',
              letterSpacing: '0.5px',
            }}
          >
            {title}
          </Typography>
          <Typography
            variant="h4"
            sx={{
              fontWeight: 700,
              fontSize: '1.75rem',
              color: 'text.primary',
              mb: 0.5,
            }}
          >
            {value}
          </Typography>
          {description && (
            <Typography
              variant="caption"
              sx={{
                color: 'text.secondary',
                fontSize: '0.75rem',
              }}
            >
              {description}
            </Typography>
          )}
        </Box>
      </Box>
    </Card>
  );
};

export default KpiCard;

