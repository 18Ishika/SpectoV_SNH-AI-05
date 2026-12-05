import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// React runs on :5173 and forwards /api calls to Django on :8000
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' } },
})
