import { useMemo } from 'react';
import { CssBaseline, Experimental_CssVarsProvider as CssVarsProvider } from '@mui/material';
import { createTheme } from '../theme/theme.js';
import { useSettingsContext } from './SettingsProvider';

const ThemeProvider = ({ children }) => {
  const {
    config: { textDirection, locale },
  } = useSettingsContext();

  const customTheme = useMemo(() => {
    const theme = createTheme(textDirection, locale);
    return theme;
  }, [textDirection, locale]);

  return (
    <CssVarsProvider
      theme={customTheme}
      defaultMode="light"
      modeStorageKey="rrm-mode"
      disableTransitionOnChange={false}
    >
      <CssBaseline enableColorScheme />
      {children}
    </CssVarsProvider>
  );
};

export default ThemeProvider;

