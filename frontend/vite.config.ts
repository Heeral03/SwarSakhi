/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // For testing on a phone (`make phone`): the built app and the API share one address,
  // so one tunnel is enough. The preview server serves only the built files, not the source.
  preview: {
    host: '127.0.0.1',
    port: 4173,
    strictPort: true,
    proxy: { '/api': 'http://127.0.0.1:8000' },
    allowedHosts: ['.ngrok-free.app', '.ngrok-free.dev', '.ngrok.app'],
  },
  test: { environment: 'jsdom', setupFiles: ['./src/test/setup.ts'] },
})
