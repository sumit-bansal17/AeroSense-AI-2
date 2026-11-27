import { defineConfig } from 'vite'
const backend = 'http://127.0.0.1:8000'
export default defineConfig({
  server: { host: '127.0.0.1', port: 5173, proxy: { '/api': backend, '/health': backend } },
  build: { rollupOptions: { output: {
    manualChunks(id) {
      if (/\/node_modules\/(?:react|react-dom|scheduler)\//.test(id)) return 'react'
      if (id.includes('/node_modules/recharts/')) return 'charts'
      if (/\/node_modules\/(?:leaflet|react-leaflet|@react-leaflet)\//.test(id)) return 'mapping'
    },
  } } },
})
