import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': 'http://localhost:8002',
      '/health': 'http://localhost:8002',
    },
  },
  build: {
    outDir: '../frontend/dist',
    emptyOutDir: true,
  },
})
