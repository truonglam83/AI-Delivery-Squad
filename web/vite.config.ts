import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// VITE_API_MODE=http: proxy /api sang server FastAPI (mặc định http://localhost:8080).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': process.env.API_TARGET ?? 'http://localhost:8080' },
  },
})
