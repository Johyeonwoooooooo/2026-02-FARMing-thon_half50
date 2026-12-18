import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const interviewOrigin = 'http://127.0.0.1:8001';

export default defineConfig({
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/interview-api': {
        target: interviewOrigin,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/interview-api/, '/api'),
        configure: (proxy) => {
          proxy.on('proxyReq', (proxyReq) => {
            proxyReq.setHeader('Origin', interviewOrigin);
          });
        },
      },
    },
  },
  base: './',
  plugins: [react()]
});
