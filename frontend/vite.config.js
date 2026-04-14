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
      '/detect': 'http://localhost:8000',
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true
      },
      '/health': 'http://localhost:8000',
      '/classes': 'http://localhost:8000',
      '/api': 'http://localhost:8000',
      '/violations_videos': 'http://localhost:8000'
    }
  }
})
