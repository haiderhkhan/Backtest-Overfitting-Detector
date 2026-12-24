import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // `npm run dev` shows the page; the numbers still come from the Python server.
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  // One file of 200 kB (zipped), mostly the chart library. It loads from this computer, so that is fine.
  build: { chunkSizeWarningLimit: 1000 },
  test: { environment: 'jsdom', setupFiles: './src/test/setup.ts' },
})
