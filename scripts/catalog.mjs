import { readdirSync, readFileSync, statSync, realpathSync } from 'node:fs'
import { resolve, sep } from 'node:path'
import { pathToFileURL } from 'node:url'
import { createHash } from 'node:crypto'
import { renderMarkdown } from '../src/markdown.js'

// Only compile course descriptions and file metadata. Downloads stay independent.
export function catalog() {
  return readdirSync('courses')
    .filter((f) => f.endsWith('.md'))
    .map((f) => {
      const [meta, ...body] = readFileSync('courses/' + f, 'utf8').split('\n')
      const course = JSON.parse(meta)
      const files = course.files.map(([type, title, name]) => {
        const filename = /\.(?:pdf|pptx?|docx?|zip|md)$/i.test(name) ? name : name + '.md'
        const ext = filename.slice(filename.lastIndexOf('.') + 1).toLowerCase()
        return {
          id: filename.replace(/\.md$/i, ''),
          ext,
          type,
          title,
          path: '/files/' + filename.split('/').map(encodeURIComponent).join('/'),
          size: statSync(publicFile(filename)).size,
        }
      })
      return { ...course, files, description: body.join('\n').trim() }
    })
    .sort((a, b) => a.order - b.order)
}

function publicFile(name) {
  const root = realpathSync('public/files')
  const file = realpathSync(resolve(root, name))
  if (!file.startsWith(root + sep)) throw Error('资料超出公开目录')
  return file
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const courses = catalog()
  if (process.argv.includes('--pages')) {
    const allowed = new Set(JSON.parse(readFileSync(0, 'utf8')))
    const pages = {}
    for (const course of courses) {
      for (const file of course.files) {
        const id = 'course:' + course.id + ':' + file.id
        if (file.ext !== 'md' || !allowed.has(id)) continue
        const raw = readFileSync(publicFile(decodeURIComponent(file.path.slice('/files/'.length))))
        pages[id] = {
          rev: createHash('sha256').update(raw).digest('hex'),
          html: renderMarkdown(raw.toString('utf8')),
        }
      }
    }
    console.log(JSON.stringify({ courses, pages }))
  } else {
    console.log(JSON.stringify(courses))
  }
}
