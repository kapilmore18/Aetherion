import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Box } from '@mui/material';
import Sidebar, { SIDEBAR_WIDTH } from './components/Sidebar';
import TopBar from './components/TopBar';
import Home from './pages/Home';
import AccessPointsPage from './pages/AccessPointsPage';
import SLOCatalog from './pages/SLOCatalog';
import SystemLog from './pages/SystemLog';

const App = () => {
  return (
    <Router>
      <Box sx={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
        {/* Universal Top Bar */}
        <TopBar />

        {/* Main Content with Sidebar */}
        <Box sx={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
          {/* Main Sidebar */}
          <Sidebar />

          {/* Main Content Area */}
          <Box
            component="main"
            sx={{
              flexGrow: 1,
              width: '100%',
              ml: 0,
              overflow: 'auto',
            }}
          >
            {/* Routes */}
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/ap" element={<AccessPointsPage />} />
              <Route path="/ap/:apName" element={<AccessPointsPage />} />
              <Route path="/slo-catalog" element={<SLOCatalog />} />
              <Route path="/system-log" element={<SystemLog />} />
            </Routes>
          </Box>
        </Box>
      </Box>
    </Router>
  );
};

export default App;
