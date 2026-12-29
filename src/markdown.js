import { marked } from 'marked'

// Both the reader and local index count h2/h3 in this exact HTML.
export function renderMarkdown(body) {
  return marked.parse(body.replace(/^# [^\n]*(\n|$)/, '').replaceAll('<', '&lt;'), { async: false })
}
