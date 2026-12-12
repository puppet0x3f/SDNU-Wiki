<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Bookmark,
  Search,
  ArrowRight,
  ChevronRight,
  ArrowUpRight,
  BookOpen,
  CalendarDays,
  Download,
  Menu,
  X,
  SlidersHorizontal,
  ChevronDown,
  ArrowLeft,
} from 'lucide-vue-next'
import {
  courses,
  notices,
  loading,
  error,
  refresh,
  checks,
  status,
  display,
  deadline,
  repo,
  email,
  icp,
  type Resource,
  type Notice,
} from './library'
import sources from '../scripts/sources.json'
import Reader from './Reader.vue'

const route = useRoute(),
  router = useRouter()
const page = computed(() => String(route.name))
const menu = ref(false),
  draft = ref(''),
  reading = ref<Resource>()
const nav = [
  ['/', '首页'],
  ['/courses', '课程资料'],
  ['/notices', '保研通知'],
  ['/about', '关于本站'],
]
const group = computed(() => ({ course: 'courses', notice: 'notices' })[page.value] || page.value)
const titles: Record<string, string> = {
  courses: '课程资料',
  notices: '保研通知',
  saved: '我的收藏',
  about: '关于本站',
  search: '搜索结果',
  home: '山师学习指南',
}
const selected = computed(() => courses.find((c) => c.id === route.params.id))
const notice = computed(() => notices.value.find((n) => n.id === route.params.id))
const query = (key: string) => String(route.query[key] || '')
watch(
  () => route.fullPath,
  () => {
    menu.value = false
    draft.value = query('q')
    reading.value = undefined
  },
  { immediate: true },
)
watch(
  () => selected.value?.name || notice.value?.title || titles[page.value],
  (t) => (document.title = (t || '页面') + ' · SDNU Wiki'),
  { immediate: true },
)
function search(term: string) {
  if (term.trim()) router.push({ path: '/search', query: { q: term.trim() } })
}
const saved = ref<string[]>([])
try {
  saved.value = JSON.parse(localStorage.getItem('sdnu.saved') || '[]')
} catch {}
function toggle(key: string) {
  saved.value = saved.value.includes(key) ? saved.value.filter((v) => v !== key) : [...saved.value, key]
  try {
    localStorage.setItem('sdnu.saved', JSON.stringify(saved.value))
  } catch {
    window.alert('浏览器禁止本地存储，本次收藏仅在当前页面有效。')
  }
}
const distinct = (values: string[]) => [...new Set(values)]
const filters = computed<[string, string, string[]][]>(() =>
  page.value === 'courses'
    ? [
        ['major', '全部专业', distinct(courses.flatMap((c) => c.majors))],
        [
          'term',
          '全部学期',
          distinct(courses.map((c) => c.term)).sort(
            (a, b) => ['大二上', '大二下', '大三上'].indexOf(a) - ['大二上', '大二下', '大三上'].indexOf(b),
          ),
        ],
      ]
    : [
        ['school', '全部院校', distinct(notices.value.map((n) => n.school))],
        [
          'college',
          '全部学院',
          distinct(
            notices.value
              .filter((n) => !query('school') || n.school === query('school'))
              .map((n) => n.college),
          ),
        ],
        ['type', '所有类型', ['夏令营', '预推免', '冬令营']],
        ['status', '全部状态', ['报名中', '未开始', '待确认', '已结束']],
      ],
)
function filter(key: string, event: Event) {
  router.replace({
    query: {
      ...route.query,
      ...(key === 'school' ? { college: undefined } : {}),
      [key]: (event.target as HTMLSelectElement).value || undefined,
    },
  })
}
function matches(...fields: string[]) {
  const text = fields.join(' ').toLowerCase().replace(/\s/g, '')
  return query('q')
    .toLowerCase()
    .trim()
    .split(/\s+/)
    .every((s) => text.includes(s))
}
const courseList = computed(() =>
  courses.filter((c) => {
    if (page.value === 'saved') return saved.value.includes('/course/' + c.id)
    if (page.value === 'search')
      return matches(c.name, ...c.aliases, ...c.majors, ...c.files.map((f) => f.title))
    if (page.value === 'courses')
      return (
        (!query('term') || query('term') === c.term) && (!query('major') || c.majors.includes(query('major')))
      )
    return true
  }),
)
const priority = (n: Notice) => ['报名中', '未开始', '待确认', '已结束'].indexOf(status(n))
const noticeList = computed(() =>
  notices.value
    .filter((n) => {
      if (page.value === 'saved') return saved.value.includes('/notice/' + n.id)
      if (page.value === 'search') return matches(n.school, n.college, n.title, n.type)
      if (page.value === 'notices')
        return filters.value.every(
          ([k]) => !query(k) || query(k) === (k === 'status' ? status(n) : n[k as keyof Notice]),
        )
      return true
    })
    .sort(
      (a, b) =>
        priority(a) - priority(b) ||
        (status(a) === '已结束'
          ? b.posted.localeCompare(a.posted)
          : (a.end || 'z').localeCompare(b.end || 'z')),
    ),
)
const home = computed(() => page.value === 'home')
const showBoth = computed(() => ['home', 'search', 'saved'].includes(page.value))

function feedback() {
  const body = '相关页面：' + location.href + '\n问题描述：\n更正依据：'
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
  <header class="top">
    <div class="wrap row">
      <RouterLink to="/" class="brand"><img src="/mark.svg" alt="" />SDNU Wiki</RouterLink>
      <nav :class="{ open: menu }">
        <RouterLink
          v-for="[link, title] in nav"
          :key="link"
          :to="link"
          :class="{ active: group === (link.slice(1) || 'home') }"
          @click="menu = false"
          >{{ title }}</RouterLink
        >
      </nav>
      <div class="utilities row">
        <RouterLink v-if="!home" to="/search" class="icon" aria-label="搜索"><Search /></RouterLink>
        <RouterLink to="/saved" class="inline" aria-label="我的收藏"
          ><Bookmark :fill="page === 'saved' ? 'currentColor' : 'none'" /><span>我的收藏</span></RouterLink
        >
        <a :href="repo" class="github" target="_blank" rel="noopener" aria-label="GitHub 仓库"
          ><svg viewBox="0 0 24 24" fill="currentColor">
            <path
              d="M12 .7a11.5 11.5 0 0 0-3.63 22.41c.58.1.79-.25.79-.56v-2.14c-3.21.7-3.89-1.37-3.89-1.37-.52-1.33-1.28-1.68-1.28-1.68-1.05-.71.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.71 1.26 3.37.96.11-.75.41-1.26.74-1.55-2.56-.29-5.25-1.28-5.25-5.69 0-1.26.45-2.29 1.19-3.1-.12-.29-.51-1.46.11-3.06 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.16-1.18 3.16-1.18.63 1.6.24 2.77.12 3.06.74.81 1.19 1.84 1.19 3.1 0 4.42-2.7 5.4-5.27 5.68.42.36.79 1.07.79 2.15v3.16c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .7Z"
            /></svg
        ></a>
        <button class="mobile icon" @click="menu = !menu" :aria-expanded="menu" aria-label="导航菜单">
          <X v-if="menu" /><Menu v-else />
        </button>
      </div>
    </div>
  </header>
  <main>
    <section v-if="home || page === 'search'" :class="home ? 'hero' : 'searchPage'">
      <div class="wrap">
        <img v-if="home" class="landscape" src="/campus.webp" alt="长清湖畔的图书馆与远山插画" />
        <div class="intro">
          <template v-if="home">
            <div class="eyebrow">SHANDONG NORMAL UNIVERSITY</div>
            <h1>山师学习指南</h1>
            <p>为山东师范大学同学整理的专业课资料与保研信息</p>
          </template>
          <h1 v-else>站内搜索</h1>
          <form class="search row" @submit.prevent="search(draft)">
            <Search /><input
              aria-label="搜索关键词"
              v-model="draft"
              type="search"
              placeholder="搜索课程、资料或院校通知…"
              :autofocus="!home"
              required
            /><button type="submit">搜索</button>
          </form>
          <div class="quick row">
            <span>快捷搜索</span
            ><button
              v-for="word in ['计算机网络', '数据结构', '预推免', '夏令营']"
              :key="word"
              @click="search(word)"
            >
              {{ word }}
            </button>
          </div>
        </div>
      </div>
    </section>
    <div class="wrap body" :class="{ landing: home }">
      <template v-if="showBoth || page === 'courses' || page === 'notices'">
        <div v-if="!home" class="heading">
          <template v-if="page !== 'search'"
            ><h1>{{ titles[page] }}</h1>
            <p v-if="page === 'courses'">按专业和建议学习学期查找。具体开课时间以所在年级培养方案为准。</p>
            <p v-else-if="page === 'notices'">时间均为北京时间。申请前请核对院校原文及最新补充通知。</p>
            <p v-else>收藏保存在此浏览器中。</p></template
          >
          <p v-else-if="query('q')">“{{ query('q') }}” 的搜索结果</p>
          <div class="filters row" v-if="!showBoth">
            <SlidersHorizontal />
            <label v-for="[key, label, options] in filters" :key="key"
              ><select :aria-label="label" :value="query(key)" @change="filter(key, $event)">
                <option value="">{{ label }}</option>
                <option v-for="v in options" :key="v">{{ v }}</option></select
              ><ChevronDown
            /></label>
            <RouterLink v-if="Object.keys(route.query).length" :to="route.path">清空筛选</RouterLink>
          </div>
        </div>
        <div v-if="page !== 'search' || query('q')" class="lists" :class="{ both: showBoth }">
          <section v-if="page !== 'courses'">
            <div class="sectionHead row">
              <CalendarDays />
              <h2>{{ page === 'notices' ? '通知列表' : '保研通知' }}</h2>
              <RouterLink v-if="home" to="/notices" class="inline">全部通知 <ArrowRight /></RouterLink
              ><span v-else>{{ noticeList.length }} 条</span>
            </div>
            <div v-if="error" class="empty">通知更新失败 <button @click="refresh">重试</button></div>
            <div v-else-if="loading && !notices.length" class="empty">正在读取通知…</div>
            <div v-else-if="!noticeList.length" class="empty">
              {{ page === 'saved' ? '还没有收藏通知' : '没有匹配的通知' }}
              <RouterLink to="/notices">全部通知</RouterLink>
            </div>
            <div class="item row" v-for="n in noticeList.slice(0, home ? 4 : undefined)" :key="n.id">
              <RouterLink :to="'/notice/' + n.id" class="entry row">
                <div class="copy">
                  <div class="newsTitle">
                    <span class="type" :class="{ summer: n.type === '夏令营' }">{{ n.type }}</span><strong
                      >{{ n.school }}<span class="dash">｜</span>{{ n.title }}</strong
                    >
                  </div>
                  <div class="meta row">
                    <span v-if="!showBoth">{{ n.college }}</span><span
                      :class="{ active: status(n) === '报名中' }"
                      >{{ status(n) }}</span
                    ><span>{{
                      n.end ? deadline(n) : status(n) === '已结束' ? n.posted + ' 发布' : deadline(n)
                    }}</span>
                  </div>
                </div>
              </RouterLink>
              <button
                class="icon save"
                :aria-label="'收藏' + n.title"
                :aria-pressed="saved.includes('/notice/' + n.id)"
                @click="toggle('/notice/' + n.id)"
              >
                <Bookmark />
              </button>
            </div>
            <details v-if="page === 'notices'" class="sources">
              <summary>信息来源与检查时间（{{ sources.length }} 个栏目）</summary>
              <div v-for="s in sources" :key="s.url">
                <a :href="s.url" target="_blank" rel="noopener">{{ s.school }} · {{ s.name }} ↗</a
                ><small
                  >{{ checks[s.url]?.failed ? '检查失败，' : '' }}上次成功
                  {{ checks[s.url]?.last?.slice(0, 16).replace('T', ' ') || '暂无记录' }}</small
                >
              </div>
            </details>
          </section>
          <section v-if="page !== 'notices'">
            <div class="sectionHead row">
              <BookOpen />
              <h2>{{ page === 'courses' ? '课程目录' : '课程资料' }}</h2>
              <RouterLink v-if="home" to="/courses" class="inline">全部课程 <ArrowRight /></RouterLink
              ><span v-else>{{ courseList.length }} 门</span>
            </div>
            <div v-if="!courseList.length" class="empty">
              {{ page === 'saved' ? '还没有收藏课程' : '没有匹配的课程' }}
              <RouterLink to="/courses">全部课程</RouterLink>
            </div>
            <div class="item row" v-for="c in courseList.slice(0, home ? 4 : undefined)" :key="c.id">
              <RouterLink :to="'/course/' + c.id" class="entry row">
                <span class="book" :class="c.id"><i /></span>
                <div class="copy">
                  <strong>{{ c.name }}</strong>
                  <div class="meta row">
                    <span>{{ c.files.length }} 份资料</span
                    ><span>{{
                      showBoth
                        ? distinct(c.files.map((f) => f.type)).join('、')
                        : '建议' + c.term + ' · ' + c.date + ' 更新'
                    }}</span>
                  </div>
                  <small v-if="page === 'search' && c.files.some((f) => matches(f.title))">{{
                    c.files
                      .filter((f) => matches(f.title))
                      .map((f) => f.title)
                      .join('、')
                  }}</small>
                </div>
                <ChevronRight v-if="home"
              /></RouterLink>
              <button
                v-if="!home"
                class="icon save"
                :aria-label="'收藏' + c.name"
                :aria-pressed="saved.includes('/course/' + c.id)"
                @click="toggle('/course/' + c.id)"
              >
                <Bookmark />
              </button>
            </div>
          </section>
        </div>
      </template>
      <template v-else-if="page === 'course' && selected">
        <button class="back inline" @click="back('/courses')"><ArrowLeft />课程资料</button>
        <div class="article">
          <div class="row title">
            <h1>{{ selected.name }}</h1>
            <button class="inline action" @click="toggle(route.path)">
              <Bookmark />{{ saved.includes(route.path) ? '已收藏' : '收藏' }}
            </button>
          </div>
          <p class="dim">
            {{ selected.majors.join(' / ') }} <span class="term">建议{{ selected.term }}学习</span>
          </p>
          <p>{{ selected.description }}</p>
          <h2>学习资料</h2>
          <p class="dim">本站原创 · {{ selected.date }} 更新 · 按建议学期编排</p>
          <div class="item row" v-for="f in selected.files" :key="f.path">
            <button class="entry read row" @click="reading = f">
              <span class="type">{{ f.type }}</span>
              <div class="copy">
                <strong>{{ f.title }}</strong>
                <div class="meta">Markdown · {{ (f.size / 1024).toFixed(1) }} KB</div>
              </div>
              <span class="preview">在线阅读</span>
            </button>
            <a class="icon" :href="f.path" :download="f.title + '.md'" :aria-label="'下载' + f.title"
              ><Download
            /></a>
          </div>
          <Reader v-if="reading" :file="reading" @close="reading = undefined" /></div
      ></template>
      <template v-else-if="page === 'notice' && notice">
        <button class="back inline" @click="back('/notices')"><ArrowLeft />保研通知</button>
        <div class="article">
          <p class="dim">{{ notice.school }} · {{ notice.college }}　{{ notice.type }}</p>
          <h1>{{ notice.title }}</h1>
          <p>{{ notice.summary }}</p>
          <dl>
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
          <p class="dim">北京时间 · {{ notice.posted }} 发布 · {{ notice.checked }} 核对</p>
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
            <button class="inline action" @click="toggle(route.path)">
              <Bookmark />{{ saved.includes(route.path) ? '已收藏' : '收藏' }}
            </button>
          </div>
        </div>
      </template>
      <div class="article" v-else-if="page === 'about'">
        <h1>关于 SDNU Wiki</h1>
        <p>
          这是一份面向山东师范大学同学的学习指南，由个人独立维护，与学校官方无隶属关系。首批内容从计算机相关课程开始，提供自学笔记、实验示例和复习题。
        </p>
        <h2>资料与信息来源</h2>
        <p>
          课程资料可直接在线阅读，也可以下载 Markdown
          原文。课程所属专业和学期仅作学习建议。保研通知整理自各院校公开栏目，经人工核对后收录，实际要求以各校最新原文为准。
        </p>
        <h2>纠错与撤回</h2>
        <p>请附上页面链接、问题描述和可核实的依据。公开反馈请勿填写个人身份信息、成绩或未授权的资料。</p>
        <a class="action primary inline" :href="feedback()" target="_blank" rel="noopener"
          >{{ email || '在 GitHub 提交反馈' }}<ArrowUpRight
        /></a>
      </div>
      <div v-else class="empty">
        {{ loading ? '正在加载…' : error ? '通知加载失败' : '没有找到这个页面' }}
        <RouterLink to="/">返回首页</RouterLink>
      </div>
    </div>
  </main>
  <footer>
    <div class="wrap row">
      <span>© SDNU Wiki　个人维护，非学校官方网站</span
      ><a v-if="icp" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener">{{ icp }}</a
      ><a :href="feedback()" target="_blank" rel="noopener" class="inline">反馈与纠错<ArrowUpRight /></a>
    </div>
  </footer>
</template>
