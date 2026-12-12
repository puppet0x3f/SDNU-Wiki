import { ref } from 'vue'
export interface Resource {
  id: string
  ext: string
  type: string
  title: string
  path: string
  size: number
}
export interface Course {
  id: string
  name: string
  majors: string[]
  aliases: string[]
  term: string
  description: string
  date: string
  files: Resource[]
}
export interface Notice {
  id: string
  school: string
  college: string
  title: string
  type: string
  start: string
  end: string
  materials: string
  checked: string
  posted: string
  closed?: boolean
  summary: string
  url: string
  apply: string
  change?: string
  supplement?: string
}
declare const __COURSES__: Course[]
export const courses = __COURSES__
export const notices = ref<Notice[]>([])
export const loading = ref(true),
  error = ref(false)
export const checks = ref<Record<string, { last: string; failed: boolean }>>({})
async function data(file: string) {
  const response = await fetch('/data/' + file + '.json', { cache: 'no-store' })
  if (!response.ok) throw Error('无法加载')
  return response.json()
}
export async function refresh() {
  loading.value = true
  try {
    const list = await data('notices')
    if (!Array.isArray(list)) throw Error()
    notices.value = list
    error.value = false
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
  checks.value = await data('sources').catch(() => ({}))
}
refresh()
function clock() {
  return new Date(Date.now() + 8 * 3600_000).toISOString().slice(0, 16)
}
export const now = ref(clock())
setInterval(() => (now.value = clock()), 15000)
window.addEventListener('focus', () => {
  now.value = clock()
  refresh()
})
export function status(n: Notice, at = now.value) {
  if (n.closed || (n.end && (n.end.length === 10 ? n.end < at.slice(0, 10) : n.end <= at))) return '已结束'
  if (n.start && n.start > at) return '未开始'
  if (!n.end || !n.start) return '待确认'
  return '报名中'
}
export const display = (s: string) => (s ? s.replace('T', ' ') : '见官网原文')
export function deadline(n: Notice) {
  if (n.end === now.value.slice(0, 10)) return '今日截止，时刻见原文'
  return n.end ? display(n.end) + ' 截止' : '截止时间见原文'
}
export const repo = 'https://github.com/puppet0x3f/SDNU-Wiki'
export const email = import.meta.env.VITE_CONTACT_EMAIL
export const icp = import.meta.env.VITE_ICP_NUMBER
