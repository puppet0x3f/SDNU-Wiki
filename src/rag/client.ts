export const ragEnabled = import.meta.env.VITE_RAG_ENABLED === 'true'
export type Domain = 'auto' | 'course' | 'notice'
export interface Scope {
  domain: Domain
  course_id?: string
  file_id?: string
  notice_id?: string
}
export interface Evidence {
  id: string
  doc_id: string
  doc_rev: string
  title: string
  href: string
  locator: { course_id?: string; file_id?: string; section?: number; notice_id?: string }
  quote: string
  passage?: string
  course?: string
  official_url?: string
  supplement_url?: string
  source_last?: string
  checked?: string
  posted?: string
  end?: string
  materials?: string
  state?: string
  checked_at?: string
  start?: string
  change?: string
  version?: number
  note?: string
  warning?: string
  material_state?: string
  event_year?: number
  cohort_year?: number
}
export interface Answer {
  request_id: string
  as_of: string
  snapshot: string
  generation: number
  coverage: Counts
  mode: 'extractive' | 'rule'
  status: 'answered' | 'abstain' | 'partial' | 'conflict'
  evidence: Evidence[]
  claims: { text: string; evidence_ids: string[] }[]
  missing: string[]
}
export interface Counts {
  intro: number
  markdown: number
  notice: number
}

const prefix = '/api/rag/v1/'
export async function availability(signal: AbortSignal): Promise<Counts> {
  const response = await fetch(prefix + 'readyz', { signal, cache: 'no-store' })
  if (!response.ok) throw Error()
  const data = await response.json()
  if (!data.ready) throw Error()
  return data.counts
}
export async function ask(question: string, scope: Scope, signal: AbortSignal): Promise<Answer> {
  const response = await fetch(prefix + 'ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, scope, external_consent: false }),
    signal,
  })
  if (response.status === 503 && (await response.json().catch(() => null))?.code === 'version_changed')
    throw Error('通知正在更新或暂时无法核验，请稍后刷新。')
  if (response.status === 429) throw Error('查询较多，请稍后重试。')
  if (response.status === 422) throw Error('请检查问题，或解除当前资料限定后重试。')
  if (!response.ok) throw Error()
  return response.json()
}

// Restore the draft, then query again. Old answers cannot override a withdrawal.
export const lastAsk = { context: '', question: '', domain: 'auto' as Domain, repeat: false }
export function cite(item: Evidence) {
  return item.href.startsWith('/#/course/') || item.href.startsWith('/#/notice/') ? item.href.slice(2) : '/'
}
