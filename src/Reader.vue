<script setup lang="ts">
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { renderMarkdown } from './markdown'
import { ragEnabled } from './rag/client'
import {
  Search,
  ChevronRight,
  ChevronDown,
  Download,
  Bookmark,
  FileText,
  ListTree,
  ArrowLeft,
  ArrowRight,
  Menu,
  X,
  Clock3,
  Link2,
  Check,
  ArrowUpRight,
  LibraryBig,
  MessageCircleQuestion,
  List,
} from 'lucide-vue-next'
import { courses, type Course, type Resource } from './library'
import SectionNav from './SectionNav.vue'
import ThemeSwitch from './ThemeSwitch.vue'
import './reader.css'

const props = defineProps<{
  course?: Course
  file?: Resource
  filtered: Course[]
  filters: [string, string, string[]][]
  saved: string[]
  feedback: string
}>()
defineEmits<{ toggle: [key: string]; filter: [key: string, event: Event] }>()
const route = useRoute()
const router = useRouter()
const drawer = ref(''),
  search = ref(''),
  searchInput = ref<HTMLInputElement>()
const shortcut = /mac|iphone|ipad/i.test(navigator.platform) ? '⌘ K' : 'Ctrl K'
const theme = defineModel<string>('theme', { required: true })
const folded = ref(new Set<string>())
function fold(id: string) {
  if (folded.value.has(id)) folded.value.delete(id)
  else folded.value.add(id)
}
function path(c: Course, f?: Resource) {
  return '/course/' + c.id + (f ? '/' + encodeURIComponent(f.id) : '')
}
const index = courses.flatMap((c) => c.files.map((f) => ({ title: f.title, to: path(c, f) })))
const position = computed(() =>
  props.file && props.course ? index.findIndex((item) => item.to === path(props.course!, props.file)) : -1,
)
const missing = computed(() =>
  Boolean((route.params.id && !props.course) || (route.params.file && !props.file)),
)
const groups = computed(() => (props.course ? [props.course] : props.filtered))
const types = computed(() => [...new Set(groups.value.flatMap((c) => c.files.map((f) => f.type)))])
const type = ref('')
const listing = computed(() =>
  groups.value
    .map((c) => ({ course: c, files: c.files.filter((f) => !type.value || f.type === type.value) }))
    .filter((g) => g.files.length),
)
const matches = computed(() => {
  const words = search.value.toLowerCase().trim().split(/\s+/)
  return courses
    .map((course) => {
      const contains = (fields: string[]) => {
        const text = fields.join(' ').toLowerCase()
        return words.every((w) => text.includes(w))
      }
      const direct = course.files.filter((file) => contains([course.name, file.type, file.title]))
      const files = direct.length
        ? direct
        : course.files.filter((file) => contains([course.name, ...course.aliases, file.type, file.title]))
      return { course, files, direct: direct.length > 0 }
    })
    .filter((group) => group.files.length)
    .sort((a, b) => Number(b.direct) - Number(a.direct))
})
function findFirst() {
  if (!search.value.trim()) return
  const first = matches.value[0]
  if (first) {
    router.push(path(first.course, first.files[0]))
    close()
  }
}
function leaveSearch(event: FocusEvent) {
  if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) search.value = ''
}
function close() {
  drawer.value = ''
  search.value = ''
  searchInput.value?.blur()
}
function keydown(e: KeyboardEvent) {
  if (e.key === 'Escape') close()
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    drawer.value = ''
    searchInput.value?.focus()
    searchInput.value?.select()
  }
}
const copied = ref(false)
async function copy() {
  try {
    await navigator.clipboard.writeText(location.href)
    copied.value = true
    setTimeout(() => (copied.value = false), 1700)
  } catch {
    window.prompt('复制资料链接', location.href)
  }
}
const content = ref<HTMLElement>()
const html = ref(''),
  failed = ref(false)
const outline = ref<{ id: string; label: string; sub: boolean }[]>([])
const current = ref('top')
let headings: HTMLElement[] = []
// A short last screen may show several headings. Keep the requested one active
// until the reader actually moves away from the landing position.
let landingY: number | undefined
function markSection() {
  if (landingY !== undefined && Math.abs(window.scrollY - landingY) < 2) return
  landingY = undefined
  const bottom =
    window.scrollY > 0 && window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2
  const visible = bottom ? headings : headings.filter((h) => h.getBoundingClientRect().top < 145)
  current.value = visible.at(-1)?.id || 'top'
}
function jump(id: string) {
  close()
  if (id === 'top') window.scrollTo(0, 0)
  else document.getElementById(id)?.scrollIntoView()
  current.value = id
  landingY = window.scrollY
}
function buildOutline() {
  headings = Array.from(content.value?.querySelectorAll<HTMLElement>('h2,h3') || [])
  outline.value = headings.map((h, i) => {
    h.id = 'section-' + i
    return { id: h.id, label: h.textContent || '', sub: h.tagName === 'H3' }
  })
  markSection()
}
const invalidSection = ref(false)
function followCitation() {
  invalidSection.value = false
  landingY = undefined
  for (const h of headings) h.classList.remove('cited')
  const section = route.query.section
  if (!html.value || !props.file || section === undefined) return
  const heading = typeof section === 'string' && /^\d+$/.test(section) && headings[Number(section)]
  if (!heading) {
    invalidSection.value = true
    jump('top')
    return
  }
  heading.classList.add('cited')
  jump(heading.id)
}
watch([() => route.path, () => props.filtered, type, html], buildOutline, { flush: 'post' })
watch([html, () => route.query.section], followCitation, { flush: 'post' })
watch(
  () => route.fullPath,
  () => {
    close()
    copied.value = false
    if (props.course) folded.value.delete(props.course.id)
    if (!types.value.includes(type.value) || route.params.id) type.value = ''
  },
)
watch(
  () => props.file,
  async (f, _, cleanup) => {
    html.value = ''
    failed.value = false
    if (!f || f.ext !== 'md') return
    const request = new AbortController()
    cleanup(() => request.abort())
    try {
      const res = await fetch(f.path, { signal: request.signal })
      if (!res.ok) throw Error()
      const body = await res.text()
      if (request.signal.aborted) return
      if (/^\s*<!doctype html/i.test(body)) throw Error()
      html.value = renderMarkdown(body)
    } catch {
      if (!request.signal.aborted) failed.value = true
    }
  },
  { immediate: true },
)
onMounted(() => {
  buildOutline()
  window.addEventListener('scroll', markSection, { passive: true })
  window.addEventListener('keydown', keydown)
})
onUnmounted(() => {
  window.removeEventListener('scroll', markSection)
  window.removeEventListener('keydown', keydown)
})
</script>
<template>
  <div class="wiki" :data-theme="theme">
    <header class="wiki-bar top">
      <RouterLink to="/" class="brand"><img src="/guide.svg" alt="" />SDNU Wiki</RouterLink>
      <div class="finder" @focusout="leaveSearch">
        <label class="row"
          ><Search /><input
            type="search"
            ref="searchInput"
            v-model="search"
            placeholder="搜索资料"
            aria-label="搜索课程与资料"
            @keydown.enter.prevent="findFirst"
            @focus="drawer = ''"
          /><kbd>{{ shortcut }}</kbd></label
        >
        <div class="results" v-if="search.trim()" @mousedown.prevent>
          <template v-for="g in matches" :key="g.course.id">
            <strong>{{ g.course.name }}</strong>
            <RouterLink v-for="f in g.files" :key="f.id" :to="path(g.course, f)" @click="close">{{
              f.title
            }}</RouterLink>
          </template>
          <p v-if="!matches.length">未找到相关资料</p>
          <RouterLink class="site-search" :to="{ path: '/search', query: { q: search.trim() } }"
            >搜索全站 <ArrowRight
          /></RouterLink>
        </div>
      </div>
      <div class="wiki-tools">
        <div class="navigation" :class="{ open: drawer === 'nav' }">
          <SectionNav active="courses" @click="close" />
        </div>
        <RouterLink to="/saved" class="inline"><Bookmark />我的收藏</RouterLink>
        <ThemeSwitch v-model="theme" />
        <button
          class="mobile icon"
          aria-label="导航菜单"
          :aria-expanded="drawer === 'nav'"
          @click="drawer = drawer === 'nav' ? '' : 'nav'"
        >
          <X v-if="drawer === 'nav'" /><Menu v-else />
        </button>
      </div>
    </header>
    <div class="wiki-mobile">
      <button
        class="inline"
        @click="drawer = drawer === 'tree' ? '' : 'tree'"
        :aria-expanded="drawer === 'tree'"
      >
        <Menu />资料目录
      </button>
      <button
        class="inline toc-button"
        @click="drawer = drawer === 'toc' ? '' : 'toc'"
        :aria-expanded="drawer === 'toc'"
      >
        本页目录<List />
      </button>
    </div>
    <button v-if="drawer" class="scrim" aria-label="关闭目录" @click="close"></button>
    <div class="wiki-layout">
      <aside class="tree" :class="{ shown: drawer === 'tree' }" aria-label="资料目录">
        <RouterLink to="/courses" class="index-link row" @click="close"><LibraryBig />资料总览</RouterLink>
        <div v-for="c in courses" :key="c.id" class="branch">
          <div class="row">
            <RouterLink :to="path(c)" @click="close">{{ c.name }}</RouterLink>
            <button
              @click="fold(c.id)"
              :aria-label="'展开或收起' + c.name"
              :aria-expanded="!folded.has(c.id)"
            >
              <ChevronRight v-if="folded.has(c.id)" /><ChevronDown v-else />
            </button>
          </div>
          <div class="leaves" v-show="!folded.has(c.id)">
            <RouterLink v-for="f in c.files" :key="f.id" :to="path(c, f)" @click="close">{{
              f.title
            }}</RouterLink>
          </div>
        </div>
        <div class="tree-links">
          <RouterLink to="/competitions">学科竞赛</RouterLink>
          <RouterLink to="/notices">保研招生</RouterLink>
          <RouterLink to="/labs">导师实习</RouterLink>
          <RouterLink to="/conferences">CCF 会议</RouterLink>
          <RouterLink to="/saved">我的收藏</RouterLink>
          <RouterLink to="/about">关于本站</RouterLink>
        </div>
      </aside>
      <main class="wiki-page">
        <div class="crumb row">
          <RouterLink to="/">首页</RouterLink><ChevronRight /><RouterLink to="/courses">课程资料</RouterLink>
          <template v-if="course"
            ><ChevronRight /><RouterLink :to="path(course)">{{ course.name }}</RouterLink></template
          >
        </div>
        <div ref="content" class="doc">
          <template v-if="missing"
            ><h1>找不到这份资料</h1>
            <RouterLink to="/courses">返回资料总览</RouterLink></template
          >
          <template v-else-if="file && course">
            <h1>{{ file.title }}</h1>
            <div class="byline row">
              <span>{{ file.type }}</span><span><Clock3 /> {{ course.date }} 更新</span>
              <RouterLink
                v-if="ragEnabled && file.ext === 'md'"
                :to="{ path: '/ask', query: { course: course.id, file: file.id } }"
                class="inline ask-this"
                ><MessageCircleQuestion />问本篇</RouterLink
              >
              <button @click="copy" class="inline">
                <Check v-if="copied" /><Link2 v-else />{{ copied ? '已复制' : '复制链接' }}
              </button>
              <a :href="file.path" :download="file.title + '.' + file.ext" class="inline"
                ><Download />下载 {{ file.ext.toUpperCase() }}</a
              >
            </div>
            <p v-if="invalidSection" class="lead" role="status">小节位置已变更，已回到文首。</p>
            <template v-if="file.ext === 'md'"
              ><p v-if="failed">资料暂时无法读取，请稍后重试。</p>
              <div v-else class="markdown" v-html="html || '正在加载…'"></div
            ></template>
            <template v-else-if="file.ext === 'pdf'">
              <a :href="file.path" target="_blank" rel="noopener">在新窗口阅读 PDF <ArrowUpRight /></a>
              <iframe :src="file.path" :title="file.title"></iframe
            ></template>
            <p v-else>请下载 {{ file.ext.toUpperCase() }} 文件后在本地查看。</p>
            <div class="pager row">
              <RouterLink v-if="index[position - 1]" :to="index[position - 1].to"
                ><small><ArrowLeft /> 上一篇</small>{{ index[position - 1].title }}</RouterLink
              >
              <RouterLink v-if="index[position + 1]" :to="index[position + 1].to" class="next"
                ><small>下一篇 <ArrowRight /></small>{{ index[position + 1].title }}</RouterLink
              >
            </div>
          </template>
          <template v-else>
            <div v-if="!course" class="library-hero">
              <h1>课程资料库</h1>
              <p>{{ courses.length }} 门课程　·　{{ index.length }} 份资料</p>
            </div>
            <div v-else class="row intro-title">
              <h1>{{ course?.name || '课程资料库' }}</h1>
              <button v-if="course" class="inline" @click="$emit('toggle', path(course))">
                <Bookmark :fill="saved.includes(path(course)) ? 'currentColor' : 'none'" />{{
                  saved.includes(path(course)) ? '已收藏' : '收藏课程'
                }}
              </button>
            </div>
            <p v-if="course" class="subline">{{ course.majors.join(' / ') }}　建议{{ course.term }}学习</p>
            <p class="lead">
              {{
                course?.description ||
                '按课程查找学习笔记、实验和复习题。学期为建议学习顺序，实际安排请以本专业培养方案为准。'
              }}
            </p>
            <div v-if="!course" class="filters row">
              <label v-for="[key, label, options] in filters" :key="key"
                ><select
                  :aria-label="label"
                  :value="route.query[key] || ''"
                  @change="$emit('filter', key, $event)"
                >
                  <option value="">{{ label }}</option>
                  <option v-for="v in options" :key="v">{{ v }}</option></select
                ><ChevronDown
              /></label>
              <RouterLink v-if="Object.keys(route.query).length" to="/courses" @click="type = ''"
                >清空筛选</RouterLink
              >
            </div>
            <div class="modes row">
              <button v-for="t in ['', ...types]" :key="t" :aria-pressed="type === t" @click="type = t">
                {{ t || '全部资料' }}
              </button>
            </div>
            <p v-if="!listing.length">没有符合条件的资料。</p>
            <section v-for="g in listing" :key="g.course.id" class="shelf">
              <h2>
                <RouterLink v-if="!course" :to="path(g.course)"
                  >{{ g.course.name }} <ChevronRight /></RouterLink
                ><template v-else>学习资料</template>
              </h2>
              <div class="resource row" v-for="f in g.files" :key="f.id">
                <RouterLink :to="path(g.course, f)" class="row"
                  ><FileText /><span>{{ f.title }}</span></RouterLink
                >
                <small>{{ f.type }}</small><small
                  >{{ f.ext.toUpperCase() }} · {{ (f.size / 1024).toFixed(1) }} KB</small
                >
                <a :href="f.path" :download="f.title + '.' + f.ext" :aria-label="'下载' + f.title"
                  ><Download
                /></a>
              </div>
            </section>
          </template>
        </div>
        <div class="wiki-end row">
          <a :href="feedback" target="_blank" rel="noopener">反馈与纠错 <ArrowUpRight /></a
          ><button @click="jump('top')">返回顶部 ↑</button>
        </div>
      </main>
      <aside class="toc" :class="{ shown: drawer === 'toc' }" aria-label="本页目录">
        <strong class="row"><ListTree />本页目录</strong>
        <button :class="{ here: current === 'top' }" @click="jump('top')">概览</button>
        <button
          v-for="h in outline"
          :key="h.id"
          :class="{ here: current === h.id, sub: h.sub }"
          @click="jump(h.id)"
        >
          {{ h.label }}
        </button>
      </aside>
    </div>
  </div>
</template>
