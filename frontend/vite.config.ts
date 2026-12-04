import { fileURLToPath, URL } from 'node:url'

import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig(({ mode }) => ({
  plugins: [
    vue(
      // Khi chạy test, không biến đường dẫn tuyệt đối trong template (ảnh ở public/) thành import:
      // trên Windows việc đó tạo URL "file:///assets/..." không hợp lệ và làm hỏng cả file test.
      mode === 'test' ? { template: { transformAssetUrls: { includeAbsolute: false } } } : undefined,
    ),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    // Khi phát triển, robots.txt và sitemap.xml do backend sinh (giống Nginx ở môi trường thật).
    proxy: {
      '/robots.txt': process.env.VITE_BACKEND_ORIGIN ?? 'http://localhost:8000',
      '/sitemap.xml': process.env.VITE_BACKEND_ORIGIN ?? 'http://localhost:8000',
    },
  },
}))
