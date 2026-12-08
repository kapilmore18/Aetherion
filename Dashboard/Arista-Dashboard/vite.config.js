import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      'lib': path.resolve(__dirname, './src/lib'),
      'theme': path.resolve(__dirname, './src/theme'),
      'components': path.resolve(__dirname, './src/components'),
      'pages': path.resolve(__dirname, './src/pages'),
      'services': path.resolve(__dirname, './src/services'),
      'providers': path.resolve(__dirname, './src/providers'),
      'reducers': path.resolve(__dirname, './src/reducers'),
    }
  }
})
