import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  // Only API_PORT is read here. Nothing from .env reaches the browser.
  const { API_PORT = '3001' } = loadEnv(mode, process.cwd(), 'API_PORT');
  // The server compares Origin with Host, so the proxy must leave Host alone.
  const proxy = { '/api': { target: `http://127.0.0.1:${API_PORT}`, changeOrigin: false } };
  return {
    plugins: [react()],
    server: { port: 5173, strictPort: true, proxy },
    preview: { proxy },
  };
});
