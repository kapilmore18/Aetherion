import { createTheme as muiCreateTheme } from '@mui/material';
import createPalette from './palette';
import shadows, { darkShadows } from './shadows';
import typography from './typography';

export const createTheme = () => {
  return muiCreateTheme({
    cssVariables: { colorSchemeSelector: 'data-rrm-color-scheme', cssVarPrefix: 'rrm' },
    shadows: ['none', ...shadows],
    colorSchemes: {
      light: {
        palette: createPalette('light'),
        shadows: ['none', ...shadows],
      },
      dark: {
        palette: createPalette('dark'),
        shadows: ['none', ...Array(shadows.length).fill(darkShadows[0])],
      },
    },
    typography,
    components: {
      MuiCssBaseline: {
        styleOverrides: (theme) => ({
          body: {
            minHeight: '100vh',
            transition: 'all 0.3s ease-in-out',
            fontFamily: [
              '"Helvetica Neue"',
              'Roboto',
              '"Myriad Pro"',
              '-apple-system',
              'BlinkMacSystemFont',
              '"Segoe UI"',
              'Arial',
              'sans-serif'
            ].join(','),
            fontFeatureSettings: 'normal',
            fontVariationSettings: 'normal',
          },
          '*': {
            fontFeatureSettings: 'normal',
            fontVariationSettings: 'normal',
          },
          // Ensure proper rendering of bold text
          'strong, b': {
            fontWeight: 700,
            fontFamily: 'inherit',
          },
          // Ensure proper rendering of italic text
          'em, i': {
            fontStyle: 'italic',
            fontFamily: 'inherit',
          },
          // Ensure proper rendering of bold italic text
          'strong em, em strong, b i, i b': {
            fontWeight: 700,
            fontStyle: 'italic',
            fontFamily: 'inherit',
          },
        }),
      },
      MuiPaper: {
        styleOverrides: {
          root: {
            backgroundImage: 'none',
          },
        },
      },
      MuiButton: {
        styleOverrides: {
          root: {
            textTransform: 'capitalize',
            fontWeight: 700,
            borderRadius: '14px',
          },
        },
      },
      MuiCard: {
        styleOverrides: {
          root: {
            borderRadius: '24px',
            boxShadow: '0px 4px 12px rgba(22, 50, 91, 0.15), 0px 2px 6px rgba(22, 50, 91, 0.10)',
            backgroundColor: 'background.paper',
            transition: 'all 0.3s ease',
            '&:hover': {
              boxShadow: '0px 8px 24px rgba(22, 50, 91, 0.20), 0px 4px 12px rgba(22, 50, 91, 0.15)',
            },
          },
        },
      },
      MuiDrawer: {
        styleOverrides: {
          paper: {
            backgroundImage: 'none',
          },
        },
      },
      MuiTypography: {
        styleOverrides: {
          root: {
            fontFamily: [
              '"Helvetica Neue"',
              'Roboto',
              '"Myriad Pro"',
              '-apple-system',
              'BlinkMacSystemFont',
              '"Segoe UI"',
              'Arial',
              'sans-serif'
            ].join(','),
          },
        },
        variants: [
          {
            props: { variant: 'body1' },
            style: {
              fontWeight: 400,
            },
          },
          {
            props: { variant: 'body2' },
            style: {
              fontWeight: 400,
            },
          },
        ],
      },
    },
  });
};

