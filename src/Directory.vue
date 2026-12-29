<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, ArrowUpRight, Bookmark, ChevronDown, ChevronRight } from 'lucide-vue-next'
import {
  sections,
  sectionKeys,
  entries,
  contains,
  feeds,
  matchesEntry,
  isPast,
  type Entry,
} from './directory'
import { courses, checks, display, loading, error, opportunityError, refresh, now } from './library'
import { ragEnabled, lastAsk } from './rag/client'
import Agenda from './Agenda.vue'
const props = defineProps<{ saved: string[] }>()
defineEmits<{ toggle: [path: string] }>()
const route = useRoute(),
  router = useRouter()
const page = computed(() => String(route.name))
const current = computed(() => sectionKeys.find((k) => k === page.value))
const home = computed(() => page.value === 'home'),
  search = computed(() => page.value === 'search'),
  savedView = computed(() => page.value === 'saved')
const param = (k: string) => String(route.query[k] || '')
const term = computed(() => param('q').trim())
function change(key: string, value: string) {
  const clear = key === 'school' ? { college: undefined } : {}
  router.replace({ query: { ...route.query, ...clear, [key]: value || undefined } })
}
const base = computed(() =>
  entries.value.filter((r) => {
    if (current.value) return current.value === r.section
    if (savedView.value) return props.saved.includes(r.path)
    if (search.value) return term.value && matchesEntry(r, term.value)
    return true
  }),
)
const filters = computed(() => {
  const distinct = (values: string[]) => [...new Set(values)]
  const orgs = distinct(base.value.map((r) => r.org))
  const types = distinct(base.value.map((r) => r.type))
  const topics = distinct(base.value.flatMap((r) => r.tags))
  const states = distinct(base.value.map((r) => r.state))
  const choices: [string, string, string[]][] = []
  if (!current.value) {
    choices.push(['section', '全部板块', sectionKeys])
  } else if (current.value === 'notices') {
    const colleges = base.value
      .filter((r) => !param('school') || r.org === param('school'))
      .map((r) => r.notice!.college)
    choices.push(
      ['school', '全部院校', orgs],
      ['college', '全部学院', distinct(colleges)],
      ['type', '所有类型', distinct([...types, '夏令营', '预推免', '冬令营'])],
      ['status', '全部状态', ['报名中', '未开始', '待确认', '已结束']],
    )
  } else {
    if (orgs.length > 1)
      choices.push(['org', current.value === 'conferences' ? '全部会议' : '全部院校', orgs])
    if (types.length > 1) choices.push(['type', '全部类型', types])
    choices.push(['tag', current.value === 'competitions' ? '全部标签' : '全部方向', topics])
    if (states.length > 1) choices.push(['status', '全部状态', states])
  }
  return choices
})
const filtered = computed(() =>
  base.value.filter((r) => {
    const values: Record<string, string> = {
      section: r.section,
      org: r.org,
      school: r.org,
      college: r.notice?.college || '',
      type: r.type,
      status: r.state,
    }
    return filters.value.every(
      ([key]) => !param(key) || (key === 'tag' ? r.tags.includes(param(key)) : values[key] === param(key)),
    )
  }),
)
const next = (r: Entry) => r.dates.find((d) => !isPast(d.time))
const rows = computed(() => {
  const list = [...filtered.value]
  if (param('sort') === 'deadline')
    return list.filter((r) => next(r)).sort((a, b) => next(a)!.time.localeCompare(next(b)!.time))
  if (savedView.value) return list.sort((a, b) => props.saved.indexOf(b.path) - props.saved.indexOf(a.path))
  if (current.value === 'notices') {
    const priority = (r: Entry) => ['报名中', '未开始', '待确认', '已结束'].indexOf(r.state)
    return list.sort(
      (a, b) =>
        priority(a) - priority(b) ||
        (a.state === '已结束'
          ? b.notice!.posted.localeCompare(a.notice!.posted)
          : (a.notice!.end || 'z').localeCompare(b.notice!.end || 'z')),
    )
  }
  if (current.value === 'conferences')
    return list.sort((a, b) => (next(a)?.time || 'z').localeCompare(next(b)?.time || 'z'))
  return list.sort((a, b) => b.date.localeCompare(a.date))
})
const limit = computed(() => Math.max(1, Number(param('page')) || 1) * 8)
const visible = computed(() => rows.value.slice(0, limit.value))
const sources = computed(() => feeds.filter((s) => s.section === current.value))
const failed = computed(() =>
  current.value === 'notices'
    ? error.value
    : current.value
      ? opportunityError.value
      : opportunityError.value || error.value,
)
function destination(r: Entry) {
  if (!search.value || !r.course) return r.path
  const direct = r.course.files.filter((f) => contains(term.value, r.course?.name, f.type, f.title))
  return direct.length === 1 ? r.path + '/' + encodeURIComponent(direct[0].id) : r.path
}
function subtitle(r: Entry) {
  if (r.course) return [r.course.files.length + ' 份资料', r.org, r.tags.join('、')]
  if (r.notice) return [r.org, r.type, r.notice.college]
  return [r.org, r.type, ...r.tags.filter((t) => t !== r.type).slice(0, 2)]
}
function due(r: Entry) {
  const closest = next(r)
  if (closest)
    return closest.time.length === 10 && closest.time === now.value.slice(0, 10)
      ? '今日截止，时刻见原文'
      : display(closest.time).slice(closest.time.slice(0, 4) === now.value.slice(0, 4) ? 5 : 0) + ' 截止'
  return r.state || r.date.slice(5).replace('-', '/') + ' 更新'
}
function openAsk() {
  Object.assign(lastAsk, {
    context: '/ask',
    domain: 'auto',
    question: term.value.slice(0, 500),
    repeat: false,
  })
}
</script>
<template>
  <div class="wrap directory">
    <div v-if="current" class="heading">
      <h1>{{ sections[current].title }}</h1>
      <p>{{ sections[current].description }}</p>
    </div>
    <div class="heading" v-if="savedView">
      <h1>我的收藏</h1>
      <p>收藏保存在此浏览器中，最近收藏的内容排在前面。</p>
    </div>
    <div v-if="current" class="filters row">
      <label v-for="[key, label, options] in filters" :key="key">
        <select
          :aria-label="label"
          :value="param(key)"
          @change="change(key, ($event.target as HTMLSelectElement).value)"
        >
          <option value="">{{ label }}</option>
          <option v-for="v in options" :key="v">{{ v }}</option></select
        ><ChevronDown />
      </label>
      <RouterLink v-if="Object.keys(route.query).length" :to="route.path">清空筛选</RouterLink>
    </div>
    <div v-if="search && !term" class="start-search">
      <h2>按板块浏览</h2>
      <RouterLink v-for="k in sectionKeys" :key="k" :to="'/' + k" class="row"
        ><component :is="sections[k].icon" />{{ sections[k].title }}<ChevronRight
      /></RouterLink>
    </div>
    <div v-else class="bulletin" :class="{ single: !home && !current }">
      <section class="stories">
        <div class="row feed-head">
          <h2 v-if="home">信息速览</h2>
          <h2 v-else-if="current" class="inline">
            {{
              current === 'notices'
                ? '通知列表'
                : current === 'conferences'
                  ? '会议征稿'
                  : current === 'labs'
                    ? '招募信息'
                    : '赛事信息'
            }}<small>{{ rows.length }} 条</small>
          </h2>
          <h2 v-else>
            {{ search ? '搜索结果' : '已收藏' }}<small>{{ rows.length }} 项</small>
          </h2>
          <div class="feed-controls row">
            <template v-if="home || current">
              <button :aria-pressed="!param('sort')" @click="change('sort', '')">
                {{ !current ? '最新收录' : '全部' }}
              </button>
              <button :aria-pressed="param('sort') === 'deadline'" @click="change('sort', 'deadline')">
                临近截止
              </button>
            </template>
            <label v-if="!current" class="inline">
              <select
                aria-label="筛选板块"
                :value="param('section')"
                @change="change('section', ($event.target as HTMLSelectElement).value)"
              >
                <option value="">全部板块</option>
                <option v-for="k in sectionKeys" :key="k" :value="k">{{ sections[k].title }}</option></select
              ><ChevronDown />
            </label>
          </div>
        </div>
        <p v-if="failed" class="empty">部分内容读取失败　<button @click="refresh">重试</button></p>
        <div v-if="!visible.length && !failed" class="empty no-stories">
          <template v-if="loading">正在加载…</template>
          <template v-else>
            {{
              param('sort')
                ? '当前范围内没有待截止的日程'
                : search
                  ? '没有找到与「' + term + '」匹配的内容'
                  : savedView
                    ? '这里还没有收藏，点击条目右侧的书签即可保存。'
                    : '没有匹配的记录'
            }}
            <RouterLink
              v-if="param('sort') || param('section') || current"
              :to="{ path: route.path, query: term ? { q: term } : {} }"
              >清空筛选</RouterLink
            >
            <RouterLink v-else-if="ragEnabled && search" to="/ask" class="action inline" @click="openAsk"
              >试试资料问答 <ArrowRight
            /></RouterLink>
            <RouterLink v-else to="/">返回首页</RouterLink>
          </template>
        </div>
        <article class="story row" :class="'cat-' + r.section" v-for="r in visible" :key="r.path">
          <RouterLink class="story-link row" :to="destination(r)">
            <div class="story-copy">
              <strong class="newsTitle">{{ r.title }}</strong>
              <div class="story-meta row">
                <span v-if="!current" class="story-kind">{{ sections[r.section].short }}</span>
                <span v-for="(word, i) in subtitle(r)" :key="i">{{ word }}</span>
              </div>
              <p v-if="current === 'labs'" class="record-extra">{{ r.item?.format || r.item?.audience }}</p>
              <p v-if="search && r.course" class="record-extra">
                {{
                  r.course.files
                    .filter((f) => contains(term, f.title))
                    .map((f) => f.title)
                    .join('、')
                }}
              </p>
            </div>
            <div class="row-status" :class="{ live: next(r), long: r.item?.ongoing }">
              <template v-if="next(r)">
                <small :title="next(r)?.label">{{ next(r)?.label }}</small>
                <span>{{ due(r) }}</span>
              </template>
              <span v-else>{{ due(r) }}</span>
            </div>
          </RouterLink>
          <button
            class="icon save"
            :aria-label="'收藏' + r.title"
            :aria-pressed="saved.includes(r.path)"
            @click="$emit('toggle', r.path)"
          >
            <Bookmark />
          </button>
        </article>
        <button
          class="more-stories inline"
          v-if="visible.length < rows.length"
          @click="change('page', String(limit / 8 + 1))"
        >
          查看更多 <ChevronDown />
        </button>
      </section>
      <aside v-if="home || current" class="rail">
        <Agenda :items="filtered" />
        <section v-if="current" class="source-list">
          <h2>信息来源</h2>
          <a v-for="s in sources" :key="s.url" :href="s.url" target="_blank" rel="noopener">
            <span>{{ s.name }} <ArrowUpRight /></span>
            <small
              >{{ checks[s.url]?.failed ? '最近检查失败 · ' : ''
              }}{{
                checks[s.url]?.last
                  ? '上次成功检查 ' + display(checks[s.url].last.slice(0, 16))
                  : '暂无检查记录'
              }}</small
            >
          </a>
          <a
            v-if="current === 'conferences'"
            href="https://www.ccf.org.cn/Academic_Evaluation/AI/"
            target="_blank"
            rel="noopener"
            ><span>CCF 推荐会议目录 <ArrowUpRight /></span
          ></a>
          <p>本站仅收录部分公开信息，申请前请核对最新原文。</p>
        </section>
        <section v-else class="reading">
          <div class="row">
            <h2>课程书架</h2>
            <RouterLink to="/courses" class="inline">全部课程 <ArrowRight /></RouterLink>
          </div>
          <RouterLink v-for="c in courses" :key="c.id" :to="'/course/' + c.id" class="row shelf-link">
            <strong>{{ c.name }}</strong><small>{{ c.files.length }} 份资料</small>
          </RouterLink>
        </section>
      </aside>
    </div>
  </div>
</template>
