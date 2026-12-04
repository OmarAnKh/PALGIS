import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

// Development: `npm run dev` serves the app on http://localhost:5173 and forwards /api to the
// backend on http://localhost:8000 (start it with `docker compose up`).
// Production: `npm run build` writes frontend/dist, which the backend serves at http://localhost:8000.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // "@/lib/utils" means "src/lib/utils" (same alias as in tsconfig.app.json)
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  // the map, chart and markdown libraries make one big file; the report and documents pages are
  // loaded separately (React.lazy), so the first download stays smaller
  build: { chunkSizeWarningLimit: 1600 },
  server: {
    proxy: { '/api': 'http://localhost:8000' },
  },
})
