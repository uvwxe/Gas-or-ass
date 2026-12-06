import { defineConfig } from 'vite'

// Dev: the browser calls same-origin `/api/*`, vite forwards it to the backend (no CORS needed).
// Override the target with VITE_PROXY_TARGET if the backend is not on localhost:8000.
export default defineConfig(({ mode }) => ({
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.VITE_PROXY_TARGET || 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  build: { sourcemap: false },
}))
