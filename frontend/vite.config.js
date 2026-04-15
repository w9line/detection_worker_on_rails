import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue()],
  build: {
    outDir: resolve(__dirname, '../static'),
    emptyOutDir: true,
    assetsDir: 'assets'
  },
  server: {
    proxy: {
      '/detect': 'http://wersp.ru',
      '/ws': {
        target: 'ws://wersp.ru',
        ws: true
      },
      '/health': 'http://wersp.ru',
      '/classes': 'http://wersp.ru',
      '/api': 'http://wersp.ru',
      '/violations_videos': 'http://wersp.ru'
    }
  }
})
