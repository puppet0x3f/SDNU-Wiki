import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { catalog } from './scripts/catalog.mjs'

export default defineConfig({
  plugins: [vue()],
  define: { __COURSES__: JSON.stringify(catalog()) },
  server: {
    host: '127.0.0.1',
    proxy: { '/api/rag/v1': 'http://127.0.0.1:' + (process.env.RAG_API_PORT || '8765') },
    fs: { deny: ['**/.env*', '**/*.{crt,pem}', '**/.git/**', '**/work/**', '**/.venv*/**'] },
  },
})
