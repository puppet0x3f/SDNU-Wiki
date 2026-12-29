import { computed } from 'vue'
import { BookOpen, GraduationCap, Microscope, Presentation, Trophy } from 'lucide-vue-next'
import {
  courses,
  notices,
  now,
  opportunities,
  status,
  type Milestone,
  type Notice,
  type Opportunity,
  type Course,
} from './library'
import admissions from '../scripts/sources.json'
import channels from '../scripts/channels.json'

export const sections = {
  competitions: {
    title: '学科竞赛',
    short: '竞赛',
    icon: Trophy,
    summary: '校内选拔、组队与报名',
    description: '校内选拔、组队要求和报名时间，按赛道分别查看。',
  },
  notices: {
    title: '保研招生',
    short: '保研',
    icon: GraduationCap,
    summary: '夏令营、预推免与直博',
    description: '查找夏令营、预推免与直博通知，核对报名和材料截止时间。',
  },
  labs: {
    title: '导师实习',
    short: '导师实习',
    icon: Microscope,
    summary: '课题组招生与科研实习',
    description: '按学校和研究方向查找导师招生、实验室与科研实习机会。',
  },
  courses: {
    title: '课程资料',
    short: '课程',
    icon: BookOpen,
    summary: '课程笔记、实验与复习题',
    description: '按课程查找学习笔记、实验和复习题。',
  },
  conferences: {
    title: 'CCF 会议',
    short: '会议',
    icon: Presentation,
    summary: '会议征稿与投稿时间',
    description: '查阅会议征稿与投稿节点，时间统一换算为北京时区。',
  },
}
export type Section = keyof typeof sections
export const sectionKeys = Object.keys(sections) as Section[]
export const feeds = [
  ...admissions.map((s) => ({ section: 'notices', name: s.school + ' · ' + s.name, url: s.url })),
  ...channels.map(({ section, name, url }) => ({ section, name, url })),
]

export function beijingTime(d: Milestone) {
  if (d.zone === 'Asia/Shanghai') return d.at
  const instant = Date.parse(d.at + (d.zone === 'AoE' ? '-12:00' : 'Z'))
  return new Date(instant + 8 * 3600_000).toISOString().slice(0, 16)
}
export const timed = (dates: Milestone[]) =>
  dates.map((d) => ({ ...d, time: beijingTime(d) })).sort((a, b) => a.time.localeCompare(b.time))
export const isPast = (time: string) =>
  time.length === 10 ? time < now.value.slice(0, 10) : time <= now.value

export interface Entry {
  section: Section
  title: string
  path: string
  org: string
  type: string
  tags: string[]
  date: string
  state: string
  dates: ReturnType<typeof timed>
  notice?: Notice
  item?: Opportunity
  course?: Course
}
function asOpportunity(item: Opportunity): Entry {
  const dates = timed(item.dates)
  const state = dates.length
    ? dates.every((d) => isPast(d.time))
      ? '已截止'
      : dates.some((d) => isPast(d.time))
        ? '部分截止'
        : '未到截止日'
    : item.ongoing
      ? '长期招收'
      : '时间待核实'
  return {
    section: item.section,
    title: item.title,
    path: '/opportunity/' + item.id,
    org: item.org,
    type: item.type,
    tags: item.tags,
    date: item.checked,
    state,
    dates,
    item,
  }
}
export const entries = computed<Entry[]>(() => {
  const news = notices.value.map((notice): Entry => ({
    section: 'notices',
    title: notice.title,
    org: notice.school,
    type: notice.type,
    path: '/notice/' + notice.id,
    tags: [notice.college],
    date: notice.checked,
    state: status(notice),
    notice,
    dates:
      notice.closed === true
        ? []
        : timed(
            [
              { label: '报名', at: notice.end, zone: 'Asia/Shanghai' },
              { label: '材料提交', at: notice.materials, zone: 'Asia/Shanghai' },
            ].filter((d) => d.at) as Milestone[],
          ),
  }))
  const books = courses.map((course): Entry => ({
    section: 'courses',
    title: course.name,
    org: course.term,
    type: '课程资料',
    path: '/course/' + course.id,
    tags: [...new Set(course.files.map((f) => f.type))],
    date: course.date,
    state: '',
    dates: [],
    course,
  }))
  return [...opportunities.value.map(asOpportunity), ...news, ...books]
})
export function contains(words: string, ...fields: (string | undefined)[]) {
  const text = fields.join(' ').toLowerCase().replace(/\s+/g, '')
  return words
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .every((w) => text.includes(w))
}
const aliases: Record<string, string> = {
  山东师范大学: '山师 SDNU',
  山东大学: '山大 SDU',
  北京大学: '北大 PKU',
  中国科学技术大学: '中科大 中国科大 USTC',
  清华大学: '清华 THU',
}
export function matchesEntry(row: Entry, q: string) {
  return contains(
    q,
    sections[row.section].title,
    row.org,
    aliases[row.org],
    row.title,
    row.type,
    ...row.tags,
    row.item?.summary,
    row.item?.location,
    row.item?.audience,
    row.item?.format,
    row.notice?.summary,
    ...(row.course?.aliases || []),
    ...(row.course?.majors || []),
    ...(row.course?.files.map((f) => f.title) || []),
  )
}
