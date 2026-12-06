import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Proxy /api to the FastAPI server during development
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
