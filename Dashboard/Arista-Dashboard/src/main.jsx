import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import SettingsProvider from './providers/SettingsProvider';
import ThemeProvider from './providers/ThemeProvider';
import App from './App';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <SettingsProvider>
      <ThemeProvider>
        <App />
      </ThemeProvider>
    </SettingsProvider>
  </StrictMode>
);
