import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// 開発サーバーは 127.0.0.1 のみで待ち受け、API は FastAPI（127.0.0.1:8000）へプロキシする
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./tests/setup.ts'],
    include: ['tests/**/*.test.{ts,tsx}'],
  },
})
