import axios from 'axios';

const API_BASE_URL = 'http://localhost:5001/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
});

export const apiService = {
  healthCheck: async () => {
    const response = await api.get('/health');
    return response.data;
  },

  getAccessPoints: async () => {
    const response = await api.get('/access_points');
    return response.data;
  },

  getAPData: async (apName) => {
    const response = await api.get(`/ap/${apName}`);
    return response.data;
  },

  getDashboardSummary: async () => {
    const response = await api.get('/dashboard/summary');
    return response.data;
  },

  getAPLocations: async () => {
    const response = await api.get('/ap-locations');
    return response.data;
  },
};

export default apiService;

