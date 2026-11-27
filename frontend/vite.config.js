import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath, URL } from 'node:url';

// Backend เดียว (Python / FastAPI, พอร์ต 8000) รับทุก /api: โมเดล + สมาชิก + ชุมชน + แอดมิน
export default defineConfig({
  plugins: [react()],
  // '@/…' = โฟลเดอร์ src/ (เช่น import X from '@/components/ui/Photo')
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5173, strictPort: true,
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } },
  },
});
