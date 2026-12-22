import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue()],
  // 카카오 JavaScript SDK에 등록된 개발 주소
  server: { host: '127.0.0.1', port: 5173, strictPort: true },
})
