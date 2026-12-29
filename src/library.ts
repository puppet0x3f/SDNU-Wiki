import { noticeStatus } from './noticeClock'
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
  closed?: boolean | ''
  event_year?: number | null
  cohort_year?: number | null
  event_id?: string
  source_key?: string
  checked_at?: string
  evidence_excerpt?: string
  supersedes?: string
  attachment_pending?: boolean
  summary: string
  url: string
  apply: string
  change?: string
  supplement?: string
}
export interface Milestone {
  label: string
  at: string
  zone: 'AoE' | 'UTC' | 'Asia/Shanghai'
}
export interface Opportunity {
  id: string
  section: 'competitions' | 'labs' | 'conferences'
  type: string
  org: string
  title: string
  summary: string
  url: string
  source_key: string
  checked: string
  posted?: string
  audience?: string
  format?: string
  location?: string
  ongoing?: boolean
  tags: string[]
  dates: Milestone[]
}
export const opportunities = ref<Opportunity[]>([])
export const opportunityError = ref(false)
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
let revision = 0
export async function refresh() {
  const id = ++revision
  loading.value = true
  const [list, more, health] = await Promise.all([
    data('notices').catch(() => null),
    data('opportunities').catch(() => null),
    data('sources').catch(() => ({})),
  ])
  if (revision !== id) return
  error.value = !Array.isArray(list)
  opportunityError.value = !Array.isArray(more)
  const records: Notice[] = error.value ? [] : list
  const superseded = new Set(records.map((n) => n.supersedes).filter(Boolean))
  notices.value = records.filter((n) => !superseded.has(n.id))
  opportunities.value = opportunityError.value ? [] : more
  checks.value = health
  loading.value = false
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
  return noticeStatus(n, at)
}
export const display = (s: string) => (s ? s.replace('T', ' ') : '见官网原文')
export function deadline(n: Notice) {
  if (n.end === now.value.slice(0, 10)) return '今日截止，时刻见原文'
  return n.end ? display(n.end) + ' 截止' : '截止时间见原文'
}
export const repo = 'https://github.com/puppet0x3f/SDNU-Wiki'
export const email = import.meta.env.VITE_CONTACT_EMAIL
export const icp = import.meta.env.VITE_ICP_NUMBER || '闽ICP备2026054762号'
