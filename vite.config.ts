import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { readdirSync, readFileSync, statSync } from 'node:fs'

// Only compile course descriptions and file metadata. Downloads stay independent.
function catalog() {
  return readdirSync('courses')
    .filter((f) => f.endsWith('.md'))
    .map((f) => {
      const [meta, ...body] = readFileSync('courses/' + f, 'utf8').split('\n')
      const course = JSON.parse(meta)
      const files = course.files.map(([type, title, name]: string[]) => {
        const path = '/files/' + name + '.md'
        return { type, title, path, size: statSync('public' + path).size }
      })
      return { ...course, files, description: body.join('\n').trim() }
    })
    .sort((a, b) => a.order - b.order)
}
export default defineConfig({
  plugins: [vue()],
  define: { __COURSES__: JSON.stringify(catalog()) },
  server: { fs: { deny: ['**/.env*', '**/*.{crt,pem}', '**/.git/**', '**/work/**'] } },
})
