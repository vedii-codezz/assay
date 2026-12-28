import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// app.html is the Peer Finder at /app; its API runs separately (uvicorn api.main:app).
const proxy = { '/api': 'http://127.0.0.1:8000' }

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { rollupOptions: { input: ['index.html', 'app.html', 'valuation/index.html', 'peer-finder/index.html', 'precedent-deals/index.html', 'source-trail/index.html'] } },
  server: { proxy },
  preview: { proxy },
})
