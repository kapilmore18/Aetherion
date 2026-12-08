import { useState } from 'react';
import {
  Box,
  Grid,
  Card,
  Typography,
  TextField,
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  useTheme,
  IconButton,
} from '@mui/material';
import { Plus, X, BookOpen } from 'lucide-react';

// Fixed cards data
const FIXED_CARDS = [
  {
    id: 'voice',
    name: 'voice',
    medianThroughput: 0.85,
    p95Latency: 0.12,
    p95Retries: 0.05,
    color: 'rgba(20, 96, 149, 0.2)', // Arista Medium Blue light
  },
  {
    id: 'gaming',
    name: 'gaming',
    medianThroughput: 0.92,
    p95Latency: 0.08,
    p95Retries: 0.03,
    color: 'rgba(170, 208, 55, 0.3)', // Arista Light Green light
  },
  {
    id: 'video',
    name: 'video',
    medianThroughput: 0.78,
    p95Latency: 0.15,
    p95Retries: 0.07,
    color: 'rgba(224, 134, 46, 0.3)', // Arista Orange light
  },
];

// Recent catalogs examples
const RECENT_CATALOGS = [
  {
    id: 'recent-1',
    name: 'streaming',
    medianThroughput: 0.88,
    p95Latency: 0.10,
    p95Retries: 0.04,
    color: 'rgba(20, 96, 149, 0.2)', // Arista Medium Blue light
  },
  {
    id: 'recent-2',
    name: 'conference',
    medianThroughput: 0.75,
    p95Latency: 0.18,
    p95Retries: 0.08,
    color: 'rgba(170, 208, 55, 0.3)', // Arista Light Green light
  },
  {
    id: 'recent-3',
    name: 'download',
    medianThroughput: 0.95,
    p95Latency: 0.05,
    p95Retries: 0.02,
    color: 'rgba(224, 134, 46, 0.3)', // Arista Orange light
  },
];

const SLOCard = ({ name, medianThroughput, p95Latency, p95Retries, color, onDelete }) => {
  const theme = useTheme();

  return (
    <Card
      elevation={0}
      sx={{
        width: 244,
        height: 180,
        borderRadius: '8px',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        backgroundColor: '#FFFFFF',
        boxShadow: `
          0px -1px 3.15px 0px rgba(22, 50, 91, 0.06),
          0px 5.7px 3.53px 0px rgba(22, 50, 91, 0.03),
          1px 10.27px 9.48px 0px rgba(22, 50, 91, 0.08),
          3px 24px 42px 0px rgba(22, 50, 91, 0.12)
        `,
        transition: 'all 0.3s ease',
        '&:hover': {
          transform: 'translateY(-2px)',
        },
      }}
    >
      {/* Colored Header */}
      <Box
        sx={{
          backgroundColor: color,
          p: 1.6,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          position: 'relative',
        }}
      >
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.2 }}>
          <BookOpen 
            size={18} 
            color={theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.95)' : 'rgba(0,0,0,0.85)'} 
          />
          <Typography
            variant="h6"
            sx={{
              fontWeight: 700,
              color: theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.95)' : 'rgba(0,0,0,0.85)',
              fontSize: '0.95rem',
              textTransform: 'capitalize',
              ml: 0.5,
            }}
          >
            {name}
          </Typography>
        </Box>
        {onDelete && (
          <IconButton
            size="small"
            onClick={(e) => {
              e.stopPropagation();
              onDelete();
            }}
            sx={{
              width: 32,
              height: 32,
              backgroundColor: theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.15)' : 'rgba(255,255,255,0.3)',
              borderRadius: '6px',
              color: theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.8)' : 'rgba(0,0,0,0.7)',
              '&:hover': {
                backgroundColor: theme.palette.mode === 'dark' ? 'rgba(255,255,255,0.25)' : 'rgba(255,255,255,0.4)',
              },
            }}
          >
            <X size={14} />
          </IconButton>
        )}
      </Box>

      {/* White Body with Parameters */}
      <Box
        sx={{
          backgroundColor: '#FFFFFF',
          p: 2,
          position: 'relative',
        }}
      >
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.2 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Typography
              variant="body2"
              sx={{
                fontSize: '0.8rem',
                fontWeight: 500,
                color: 'text.primary',
                whiteSpace: 'nowrap',
              }}
            >
              Median Throughput:
            </Typography>
            <Box
              component="span"
              sx={{
                display: 'inline-block',
                px: 1.2,
                py: 0.4,
                borderRadius: '6px',
                backgroundColor: 'rgba(115, 138, 150, 0.08)', // Arista Gray Blue very light
                fontSize: '0.8rem',
                fontWeight: 500,
                color: 'text.primary',
                border: 'none',
              }}
            >
              {medianThroughput.toFixed(2)}
            </Box>
          </Box>

          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Typography
              variant="body2"
              sx={{
                fontSize: '0.8rem',
                fontWeight: 500,
                color: 'text.primary',
                whiteSpace: 'nowrap',
              }}
            >
              P95 Latency:
            </Typography>
            <Box
              component="span"
              sx={{
                display: 'inline-block',
                px: 1.2,
                py: 0.4,
                borderRadius: '6px',
                backgroundColor: 'rgba(115, 138, 150, 0.08)', // Arista Gray Blue very light
                fontSize: '0.8rem',
                fontWeight: 500,
                color: 'text.primary',
                border: 'none',
              }}
            >
              {p95Latency.toFixed(2)}
            </Box>
          </Box>

          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Typography
              variant="body2"
              sx={{
                fontSize: '0.8rem',
                fontWeight: 500,
                color: 'text.primary',
                whiteSpace: 'nowrap',
              }}
            >
              P95 Retries:
            </Typography>
            <Box
              component="span"
              sx={{
                display: 'inline-block',
                px: 1.2,
                py: 0.4,
                borderRadius: '6px',
                backgroundColor: 'rgba(115, 138, 150, 0.08)', // Arista Gray Blue very light
                fontSize: '0.8rem',
                fontWeight: 500,
                color: 'text.primary',
                border: 'none',
              }}
            >
              {p95Retries.toFixed(2)}
            </Box>
          </Box>
        </Box>
      </Box>
    </Card>
  );
};

const AddCardButton = ({ onClick }) => {
  const theme = useTheme();

  return (
    <Card
      elevation={0}
      onClick={onClick}
      sx={{
        width: 244,
        height: 180,
        borderRadius: '8px',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        backgroundColor: '#FFFFFF',
        boxShadow: `
          0px -1px 3.15px 0px rgba(22, 50, 91, 0.06),
          0px 5.7px 3.53px 0px rgba(22, 50, 91, 0.03),
          1px 10.27px 9.48px 0px rgba(22, 50, 91, 0.08),
          3px 24px 42px 0px rgba(22, 50, 91, 0.12)
        `,
        cursor: 'pointer',
        transition: 'all 0.3s ease',
        '&:hover': {
          transform: 'translateY(-2px)',
        },
      }}
    >
      {/* Colored Header */}
      <Box
        sx={{
          backgroundColor: 'rgba(20, 96, 149, 0.15)', // Arista Medium Blue light
          p: 1.6,
          display: 'flex',
          alignItems: 'center',
          gap: 0.8,
          position: 'relative',
        }}
      >
        <BookOpen size={18} color={theme.palette.mode === 'dark' ? 'rgba(0,0,0,0.8)' : 'rgba(0,0,0,0.7)'} />
        <Typography
          variant="h6"
          sx={{
            fontWeight: 700,
            color: theme.palette.mode === 'dark' ? 'rgba(0,0,0,0.9)' : 'rgba(0,0,0,0.85)',
            fontSize: '0.95rem',
            textTransform: 'capitalize',
            ml: 0.5,
          }}
        >
          Add SLO
        </Typography>
      </Box>

      {/* White Body */}
      <Box
        sx={{
          backgroundColor: '#FFFFFF',
          flex: 1,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          position: 'relative',
        }}
      >
        <Plus 
          size={48} 
          color={theme.palette.mode === 'dark' ? 'rgba(0,0,0,0.6)' : 'rgba(0,0,0,0.4)'} 
          strokeWidth={2.5}
        />
      </Box>
    </Card>
  );
};

const SLOCatalog = () => {
  const theme = useTheme();
  const [customCards, setCustomCards] = useState([]);
  const [openDialog, setOpenDialog] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    medianThroughput: '',
    p95Latency: '',
    p95Retries: '',
  });

  const handleOpenDialog = () => {
    setOpenDialog(true);
  };

  const handleCloseDialog = () => {
    setOpenDialog(false);
    setFormData({
      name: '',
      medianThroughput: '',
      p95Latency: '',
      p95Retries: '',
    });
  };

  const handleInputChange = (field, value) => {
    // Validate that values are between 0 and 1
    if (field === 'name') {
      setFormData({ ...formData, [field]: value });
    } else {
      const numValue = parseFloat(value);
      if (value === '' || (!isNaN(numValue) && numValue >= 0 && numValue <= 1)) {
        setFormData({ ...formData, [field]: value });
      }
    }
  };

  const handleCreate = () => {
    if (
      formData.name.trim() &&
      formData.medianThroughput !== '' &&
      formData.p95Latency !== '' &&
      formData.p95Retries !== ''
    ) {
      const newCard = {
        id: `custom-${Date.now()}`,
        name: formData.name.trim(),
        medianThroughput: parseFloat(formData.medianThroughput),
        p95Latency: parseFloat(formData.p95Latency),
        p95Retries: parseFloat(formData.p95Retries),
        color: 'rgba(115, 138, 150, 0.2)', // Arista Gray Blue light - Default color for custom cards
      };
      setCustomCards([...customCards, newCard]);
      handleCloseDialog();
    }
  };

  const handleDeleteCustom = (id) => {
    setCustomCards(customCards.filter((card) => card.id !== id));
  };

  const allCards = [...FIXED_CARDS, ...customCards];

  return (
    <Box sx={{ width: '100%', p: 2.4, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
      {/* Header */}
      <Box sx={{ mb: 2.4, textAlign: 'center', width: '100%' }}>
        <Typography
          variant="h2"
          sx={{
            fontWeight: 800,
            mb: 0.4,
            fontSize: '2rem',
            background: `linear-gradient(135deg, ${theme.palette.primary.main} 0%, ${theme.palette.primary.dark} 100%)`,
            WebkitBackgroundClip: 'text',
            WebkitTextFillColor: 'transparent',
            backgroundClip: 'text',
          }}
        >
          SLO Catalog
        </Typography>
        <Typography variant="body1" sx={{ color: 'text.secondary', fontWeight: 500, fontSize: '0.875rem' }}>
          Service Level Objective configurations
        </Typography>
      </Box>

      {/* Main Cards Grid */}
      <Box sx={{ 
        mb: 4, 
        width: '100%', 
        display: 'flex', 
        flexDirection: 'column', 
        alignItems: 'center',
        p: 3,
        borderRadius: '16px',
        backgroundColor: 'rgba(20, 96, 149, 0.05)', // Arista Medium Blue very light background
      }}>
        <Typography
          variant="h6"
          sx={{
            fontWeight: 700,
            fontSize: '1.125rem',
            mb: 2,
            color: 'text.primary',
            textAlign: 'center',
            width: '100%',
          }}
        >
          SLO Configurations
        </Typography>
        <Grid container spacing={2.4} justifyContent="center">
          <Grid item>
            <AddCardButton onClick={handleOpenDialog} />
          </Grid>
          {allCards.map((card) => (
            <Grid item key={card.id}>
              <SLOCard
                name={card.name}
                medianThroughput={card.medianThroughput}
                p95Latency={card.p95Latency}
                p95Retries={card.p95Retries}
                color={card.color}
                onDelete={FIXED_CARDS.find((fc) => fc.id === card.id) ? null : () => handleDeleteCustom(card.id)}
              />
            </Grid>
          ))}
        </Grid>
      </Box>

      {/* Divider */}
      <Box sx={{ width: '100%', mb: 4, display: 'flex', justifyContent: 'center' }}>
        <Box
          sx={{
            width: '80%',
            height: '2px',
            background: `linear-gradient(90deg, transparent 0%, ${theme.palette.primary.main} 50%, transparent 100%)`,
          }}
        />
      </Box>

      {/* Recent Catalogs */}
      <Box sx={{ 
        width: '100%', 
        display: 'flex', 
        flexDirection: 'column', 
        alignItems: 'center',
        p: 3,
        borderRadius: '16px',
        backgroundColor: 'rgba(170, 208, 55, 0.05)', // Arista Light Green very light background
      }}>
        <Typography
          variant="h6"
          sx={{
            fontWeight: 700,
            fontSize: '1.125rem',
            mb: 2,
            color: 'text.primary',
            textAlign: 'center',
            width: '100%',
          }}
        >
          Recent Catalogs
        </Typography>
        <Grid container spacing={2.4} justifyContent="center">
          {RECENT_CATALOGS.map((catalog) => (
            <Grid item key={catalog.id}>
              <SLOCard
                name={catalog.name}
                medianThroughput={catalog.medianThroughput}
                p95Latency={catalog.p95Latency}
                p95Retries={catalog.p95Retries}
                color={catalog.color}
                onDelete={null}
              />
            </Grid>
          ))}
        </Grid>
      </Box>

      {/* Create Custom Card Dialog */}
      <Dialog
        open={openDialog}
        onClose={handleCloseDialog}
        maxWidth="md"
        fullWidth
        PaperProps={{
          sx: {
            backgroundColor: 'background.paper',
            borderRadius: '16px',
            maxWidth: '600px',
            boxShadow: `
              0px -1px 3.15px 0px rgba(0, 0, 0, 0.06),
              0px 5.7px 3.53px 0px rgba(0, 0, 0, 0.03),
              1px 10.27px 9.48px 0px rgba(0, 0, 0, 0.08),
              3px 24px 42px 0px rgba(0, 0, 0, 0.12)
            `,
          },
        }}
      >
        <DialogTitle
          sx={{
            fontWeight: 700,
            fontSize: '1.5rem',
            pb: 2,
            pt: 3,
            px: 3,
            borderBottom: 1,
            borderColor: 'divider',
          }}
        >
          Create Custom SLO
        </DialogTitle>
        <DialogContent sx={{ px: 3, pt: 3, pb: 2 }}>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
            <TextField
              label="Name"
              value={formData.name}
              onChange={(e) => handleInputChange('name', e.target.value)}
              fullWidth
              placeholder="Enter SLO name (e.g., streaming, conference)"
              variant="outlined"
              sx={{
                '& .MuiOutlinedInput-root': {
                  borderRadius: '8px',
                  fontSize: '0.95rem',
                },
                '& .MuiInputLabel-root': {
                  fontSize: '0.95rem',
                },
              }}
            />
            <Box sx={{ display: 'flex', gap: 2 }}>
              <TextField
                label="Median Throughput"
                type="number"
                value={formData.medianThroughput}
                onChange={(e) => handleInputChange('medianThroughput', e.target.value)}
                fullWidth
                placeholder="0.00 - 1.00"
                variant="outlined"
                inputProps={{
                  min: 0,
                  max: 1,
                  step: 0.01,
                }}
                helperText="Value between 0 and 1"
                sx={{
                  '& .MuiOutlinedInput-root': {
                    borderRadius: '8px',
                    fontSize: '0.95rem',
                  },
                  '& .MuiInputLabel-root': {
                    fontSize: '0.95rem',
                  },
                  '& .MuiFormHelperText-root': {
                    fontSize: '0.8rem',
                  },
                }}
              />
              <TextField
                label="P95 Latency"
                type="number"
                value={formData.p95Latency}
                onChange={(e) => handleInputChange('p95Latency', e.target.value)}
                fullWidth
                placeholder="0.00 - 1.00"
                variant="outlined"
                inputProps={{
                  min: 0,
                  max: 1,
                  step: 0.01,
                }}
                helperText="Value between 0 and 1"
                sx={{
                  '& .MuiOutlinedInput-root': {
                    borderRadius: '8px',
                    fontSize: '0.95rem',
                  },
                  '& .MuiInputLabel-root': {
                    fontSize: '0.95rem',
                  },
                  '& .MuiFormHelperText-root': {
                    fontSize: '0.8rem',
                  },
                }}
              />
              <TextField
                label="P95 Retries"
                type="number"
                value={formData.p95Retries}
                onChange={(e) => handleInputChange('p95Retries', e.target.value)}
                fullWidth
                placeholder="0.00 - 1.00"
                variant="outlined"
                inputProps={{
                  min: 0,
                  max: 1,
                  step: 0.01,
                }}
                helperText="Value between 0 and 1"
                sx={{
                  '& .MuiOutlinedInput-root': {
                    borderRadius: '8px',
                    fontSize: '0.95rem',
                  },
                  '& .MuiInputLabel-root': {
                    fontSize: '0.95rem',
                  },
                  '& .MuiFormHelperText-root': {
                    fontSize: '0.8rem',
                  },
                }}
              />
            </Box>
          </Box>
        </DialogContent>
        <DialogActions
          sx={{
            p: 3,
            pt: 2,
            borderTop: 1,
            borderColor: 'divider',
            justifyContent: 'flex-end',
            gap: 1.6,
          }}
        >
          <Button
            onClick={handleCloseDialog}
            sx={{
              borderRadius: '8px',
              textTransform: 'none',
              fontWeight: 600,
              px: 2.4,
              py: 1,
              fontSize: '0.95rem',
            }}
          >
            Cancel
          </Button>
          <Button
            onClick={handleCreate}
            variant="contained"
            disabled={
              !formData.name.trim() ||
              formData.medianThroughput === '' ||
              formData.p95Latency === '' ||
              formData.p95Retries === ''
            }
            sx={{
              borderRadius: '8px',
              textTransform: 'none',
              fontWeight: 600,
              px: 2.4,
              py: 1,
              fontSize: '0.95rem',
              boxShadow: 'none',
              '&:hover': {
                boxShadow: 'none',
              },
            }}
          >
            Create
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default SLOCatalog;

