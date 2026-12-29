<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Bookmark,
  Search,
  ArrowUpRight,
  ArrowRight,
  TrendingUp,
  Menu,
  X,
  ArrowLeft,
  MessageCircleQuestion,
} from 'lucide-vue-next'
import {
  courses,
  notices,
  loading,
  error,
  opportunityError,
  refresh,
  status,
  display,
  deadline,
  repo,
  email,
  icp,
} from './library'
import { entries, sections, sectionKeys } from './directory'
import Reader from './Reader.vue'
import ThemeSwitch from './ThemeSwitch.vue'
import Ask from './Ask.vue'
import Directory from './Directory.vue'
import OpportunityDetail from './OpportunityDetail.vue'
import { ragEnabled } from './rag/client'

const route = useRoute(),
  router = useRouter()
const page = computed(() => String(route.name))
const home = computed(() => page.value === 'home')
const reading = computed(() => page.value === 'course' || page.value === 'courses')
const menu = ref(false),
  draft = ref('')
const searchInput = ref<HTMLInputElement>()
const shortcut = /mac|iphone|ipad/i.test(navigator.platform) ? '⌘ K' : 'Ctrl K'
const notice = computed(() => notices.value.find((n) => n.id === route.params.id))
const record = computed(() => entries.value.find((r) => r.path === route.path))
const selected = computed(() => courses.find((c) => c.id === route.params.id))
const file = computed(() => selected.value?.files.find((f) => f.id === route.params.file))
const group = computed(() => record.value?.section || page.value)
const directory = computed(() =>
  ['saved', 'search', 'competitions', 'notices', 'labs', 'conferences'].includes(page.value),
)
const titles: Record<string, string> = {
  home: '山师学习指南',
  saved: '我的收藏',
  about: '关于本站',
  ask: '资料问答',
  search: '站内搜索',
  ...Object.fromEntries(sectionKeys.map((k) => [k, sections[k].title])),
}
const saved = ref<string[]>([])
const theme = ref('auto')
try {
  theme.value = localStorage.getItem('sdnu.reader.theme') || 'auto'
  saved.value = JSON.parse(localStorage.getItem('sdnu.saved') || '[]')
} catch {}
watch(theme, (value) => {
  try {
    localStorage.setItem('sdnu.reader.theme', value)
  } catch {}
})
function toggle(key: string) {
  saved.value = saved.value.includes(key) ? saved.value.filter((v) => v !== key) : [...saved.value, key]
  try {
    localStorage.setItem('sdnu.saved', JSON.stringify(saved.value))
  } catch {
    window.alert('浏览器禁止本地存储，本次收藏仅在当前页面有效。')
  }
}
function search(q: string) {
  if (q.trim()) router.push({ path: '/search', query: { q: q.trim() } })
  else router.push('/search')
}
function focusSearch(e: KeyboardEvent) {
  if (reading.value || !(e.ctrlKey || e.metaKey) || e.key.toLowerCase() !== 'k') return
  e.preventDefault()
  menu.value = false
  if (!searchInput.value?.offsetWidth) return router.push('/search')
  searchInput.value.focus()
  searchInput.value.select()
}
onMounted(() => window.addEventListener('keydown', focusSearch))
onUnmounted(() => window.removeEventListener('keydown', focusSearch))
const distinct = (items: string[]) => [...new Set(items)]
const courseFilters: [string, string, string[]][] = [
  ['major', '全部专业', distinct(courses.flatMap((c) => c.majors))],
  [
    'term',
    '全部学期',
    distinct(courses.map((c) => c.term)).sort(
      (a, b) => ['大二上', '大二下', '大三上'].indexOf(a) - ['大二上', '大二下', '大三上'].indexOf(b),
    ),
  ],
]
const filtered = computed(() =>
  courses.filter(
    (c) =>
      (!route.query.term || route.query.term === c.term) &&
      (!route.query.major || c.majors.includes(String(route.query.major))),
  ),
)
function filter(key: string, event: Event) {
  router.replace({ query: { ...route.query, [key]: (event.target as HTMLSelectElement).value || undefined } })
}
watch(
  () => route.fullPath,
  (path, previous) => {
    menu.value = false
    if (
      previous &&
      path.split('?')[0] !== previous.split('?')[0] &&
      (directory.value || page.value === 'opportunity' || page.value === 'notice')
    )
      refresh()
    draft.value = String(route.query.q || '')
  },
  { immediate: true },
)
watch(
  () => file.value?.title || selected.value?.name || record.value?.title || titles[page.value],
  (t) => (document.title = (t || '页面') + ' · SDNU Wiki'),
  { immediate: true },
)
function feedback() {
  const body = '相关页面　' + location.href + '\n问题描述\n更正依据'
  return email
    ? 'mailto:' + email + '?subject=SDNU%20Wiki%20反馈&body=' + encodeURIComponent(body)
    : repo + '/issues/new?body=' + encodeURIComponent(body)
}
function back(path: string) {
  if (window.history.state?.back) router.back()
  else router.push(path)
}
</script>

<template>
  <Reader
    v-if="reading"
    v-model:theme="theme"
    :course="selected"
    :file="file"
    :filtered="filtered"
    :filters="courseFilters"
    :saved="saved"
    :feedback="feedback()"
    @toggle="toggle"
    @filter="filter"
  />
  <div v-else class="portal" :class="{ home }" :data-theme="theme">
    <header class="top" @keydown.esc="menu = false">
      <div class="row">
        <RouterLink to="/" class="brand"><img src="/guide.svg" alt="" />SDNU Wiki</RouterLink>
        <form v-if="page !== 'search'" class="top-search row" role="search" @submit.prevent="search(draft)">
          <button aria-label="搜索" type="submit"><Search /></button>
          <input
            ref="searchInput"
            v-model="draft"
            aria-label="搜索关键词"
            type="search"
            placeholder="搜索全站"
            @focus="menu = false"
          />
          <kbd>{{ shortcut }}</kbd>
        </form>
        <div class="navigation" :class="{ open: menu }">
          <nav aria-label="主导航" @click="menu = false">
            <RouterLink to="/" class="mobile" :class="{ active: home }">首页</RouterLink>
            <div class="mobile-sections">
              <RouterLink v-for="k in sectionKeys" :key="k" :to="'/' + k" :class="{ active: group === k }">{{
                sections[k].title
              }}</RouterLink>
            </div>
            <RouterLink to="/about" class="mobile">关于本站</RouterLink>
          </nav>
          <div class="menu-tools row">
            <RouterLink v-if="ragEnabled" to="/ask" class="inline ask-link" @click="menu = false">
              <MessageCircleQuestion />问资料
            </RouterLink>
            <ThemeSwitch v-model="theme" />
          </div>
        </div>
        <div class="utilities row">
          <RouterLink v-if="page !== 'search'" to="/search" class="search-link icon" aria-label="搜索">
            <Search />
          </RouterLink>
          <RouterLink to="/saved" class="icon" aria-label="我的收藏" title="我的收藏">
            <Bookmark :fill="page === 'saved' ? 'currentColor' : 'none'" />
          </RouterLink>
          <button class="mobile icon" @click="menu = !menu" :aria-expanded="menu" aria-label="导航菜单">
            <X v-if="menu" /><Menu v-else />
          </button>
        </div>
      </div>
    </header>
    <main>
      <section v-if="home" class="home-index wrap">
        <div class="home-title">
          <img src="/guide.svg" alt="" />
          <h1>山师学习指南</h1>
          <p>为山师同学整理课程资料，汇总竞赛与升学科研机会。</p>
        </div>
        <nav class="section-index" aria-label="板块索引">
          <RouterLink v-for="k in sectionKeys" :key="k" :to="'/' + k" :aria-label="sections[k].title">
            <component :is="sections[k].icon" />
            <strong>{{ sections[k].title }}</strong>
            <span>{{ sections[k].summary }}</span>
            <ArrowRight />
          </RouterLink>
        </nav>
      </section>
      <section v-else-if="page === 'search'" class="intro wrap">
        <h1>站内搜索</h1>
        <form class="search row" role="search" @submit.prevent="search(draft)">
          <Search /><input
            ref="searchInput"
            aria-label="搜索关键词"
            v-model="draft"
            type="search"
            placeholder="搜竞赛、院校、研究方向、课程或会议"
            autofocus
            required
          />
          <button type="submit" class="primary">搜索</button>
        </form>
      </section>
      <div v-if="page === 'search'" class="quick row wrap">
        <span class="inline"><TrendingUp />快捷搜索</span>
        <button
          v-for="word in ['数学建模', '夏令营', '大模型', '计网', 'ICML']"
          :key="word"
          @click="search(word)"
        >
          {{ word }}
        </button>
      </div>
      <Ask v-if="page === 'ask' && ragEnabled" :key="route.fullPath" />
      <Directory v-else-if="directory" :key="page" :saved="saved" @toggle="toggle" />
      <div v-else-if="!home" class="wrap body">
        <OpportunityDetail
          v-if="page === 'opportunity' && record?.item"
          :row="record"
          :item="record.item"
          :saved="saved.includes(route.path)"
          @back="back('/' + record.section)"
          @toggle="toggle(route.path)"
        />
        <template v-else-if="page === 'notice' && notice">
          <button class="back inline" @click="back('/notices')"><ArrowLeft />保研招生</button>
          <div class="article">
            <p class="dim">{{ notice.school }} · {{ notice.college }}　{{ notice.type }}</p>
            <h1>{{ notice.title }}</h1>
            <p>{{ notice.summary }}</p>
            <dl>
              <template v-if="notice.event_year"
                ><dt>活动年度</dt>
                <dd>{{ notice.event_year }} 年</dd></template
              >
              <template v-if="notice.cohort_year"
                ><dt>适用届别</dt>
                <dd>{{ notice.cohort_year }} 届</dd></template
              >
              <dt>报名状态</dt>
              <dd>{{ status(notice) }}</dd>
              <dt>报名开始</dt>
              <dd>{{ display(notice.start) }}</dd>
              <dt>报名截止</dt>
              <dd>{{ deadline(notice) }}</dd>
              <dt>材料截止</dt>
              <dd>{{ display(notice.materials) }}</dd>
              <template v-if="notice.change"
                ><dt>变更说明</dt>
                <dd>{{ notice.change }}</dd></template
              >
            </dl>
            <p class="dim">
              北京时间 · {{ notice.posted }} 发布 · {{ display(notice.checked_at || notice.checked) }} 核对
            </p>
            <div class="actions row">
              <a class="inline action primary" :href="notice.url" target="_blank" rel="noopener"
                >查看官网原文<ArrowUpRight
              /></a>
              <a
                v-if="notice.supplement"
                :href="notice.supplement"
                class="inline action"
                target="_blank"
                rel="noopener"
                >补充公告</a
              >
              <a
                v-if="notice.apply && status(notice) !== '已结束'"
                :href="notice.apply"
                class="inline action"
                target="_blank"
                rel="noopener"
                >报名入口<ArrowUpRight
              /></a>
              <RouterLink
                v-if="ragEnabled"
                :to="{ path: '/ask', query: { notice: notice.id } }"
                class="inline action"
              >
                核对截止时间 <ArrowRight />
              </RouterLink>
              <button class="inline action" @click="toggle(route.path)">
                <Bookmark />{{ saved.includes(route.path) ? '已收藏' : '收藏' }}
              </button>
            </div>
          </div>
        </template>
        <div class="article" v-else-if="page === 'about'">
          <h1>关于 SDNU Wiki</h1>
          <p>
            这是一份面向山东师范大学同学的学习指南，由个人独立维护，与学校官方无隶属关系。这里汇集学科竞赛、保研招生、导师实习、课程资料和
            CCF 会议日程。
          </p>
          <h2>资料与信息来源</h2>
          <p>
            课程资料可直接在线阅读，也可以下载 Markdown
            原文。课程所属专业和学期仅作学习建议。其他信息整理自学校、课题组与会议官网。采集程序按配置检查公开页面，更新经核对后收录。本站只覆盖部分来源，申请或投稿前请查看最新原文。
          </p>
          <h2>纠错与撤回</h2>
          <p>请附上页面链接、问题描述和可核实的依据。公开反馈请勿填写个人身份信息、成绩或未授权的资料。</p>
          <a class="action primary inline" :href="feedback()" target="_blank" rel="noopener"
            >{{ email || '在 GitHub 提交反馈' }}<ArrowUpRight
          /></a>
        </div>
        <div v-else class="empty">
          {{
            loading
              ? '正在加载…'
              : (page === 'notice' ? error : opportunityError)
                ? '内容加载失败'
                : '没有找到这个页面'
          }}
          <RouterLink to="/">返回首页</RouterLink>
        </div>
      </div>
    </main>
    <footer>
      <div class="wrap row">
        <span>© SDNU Wiki　个人维护，非学校官方网站</span
        ><a v-if="icp" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener">{{ icp }}</a>
        <div class="footer-links inline">
          <RouterLink to="/about">关于本站</RouterLink
          ><a :href="repo" target="_blank" rel="noopener">GitHub</a
          ><a :href="feedback()" target="_blank" rel="noopener">反馈与纠错 <ArrowUpRight /></a>
        </div>
      </div>
    </footer>
  </div>
</template>
