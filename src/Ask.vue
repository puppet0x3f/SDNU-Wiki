<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  CalendarDays,
  ChevronDown,
  CornerDownLeft,
  LibraryBig,
  Link2,
  Search,
  X,
} from 'lucide-vue-next'
import { courses, notices } from './library'
import {
  ask,
  availability,
  cite,
  lastAsk,
  type Answer,
  type Counts,
  type Domain,
  type Scope,
} from './rag/client'
import './ask.css'

const route = useRoute()
const context = route.fullPath
const course = courses.find((c) => c.id === route.query.course)
const file = course?.files.find((f) => f.id === route.query.file)
const noticeId = String(route.query.notice || '')
const notice = computed(() => notices.value.find((n) => n.id === noticeId))
const limited = Boolean(file || noticeId || route.query.course || route.query.file)
const scope: Scope = noticeId
  ? { domain: 'notice', notice_id: noticeId }
  : limited
    ? {
        domain: 'course',
        course_id: String(route.query.course || ''),
        file_id: String(route.query.file || ''),
      }
    : { domain: 'auto' }
const domains = { auto: '全部', course: '课程资料', notice: '保研通知' }
const backHere = lastAsk.context === context
const domain = ref<Domain>(limited ? scope.domain : backHere ? lastAsk.domain : 'auto')
const question = ref(backHere ? lastAsk.question : noticeId ? '这条通知的报名截止时间是什么时候？' : '')
const result = ref<Answer | null>(null)
const busy = ref(false)
const offline = ref(false)
const message = ref('')
const counts = ref<Counts>()
const input = ref<HTMLTextAreaElement>()
const expanded = ref('')
const examples = computed(() => {
  const book = [
    ['计算机网络', 'UDP 长度为 36 字节时，应用数据有多长？'],
    ['操作系统', 'FIFO 和 LRU 各缺页几次？'],
    ['算法设计', '为什么背包问题要倒序遍历？'],
  ]
  const news = [
    ['北京大学', '北大 2026 年计算机学院夏令营何时截止？'],
    ['中国科大', '中科大 2026 年科学营还可以报名吗？'],
    ['全部院校', '目前有哪些通知还在报名？'],
  ]
  if (file?.id === 'udp')
    return [
      book[0],
      ['首部分析', '示例中的目的端口是多少？'],
      ['独立练习', '长度为 0030，IHL 为 6，负载和 IP 总长度是多少？'],
    ]
  if (file) return []
  if (noticeId)
    return [
      ['报名时间', '报名开始和截止时间是什么时候？'],
      ['材料要求', '材料截止时间是什么时候？'],
    ]
  return domain.value === 'notice'
    ? news
    : domain.value === 'course'
      ? book
      : [book[0], news[0], book[1], news[1]]
})
const extra = computed(() => (result.value?.mode === 'extractive' ? result.value.evidence.slice(1) : []))
let pending: AbortController | undefined
let nextMinute: ReturnType<typeof setTimeout> | undefined
const probe = new AbortController()
async function check() {
  const timer = setTimeout(() => probe.abort(), 2500)
  try {
    counts.value = await availability(probe.signal)
    offline.value = false
  } catch {
    offline.value = true
  } finally {
    clearTimeout(timer)
  }
}
function cancel() {
  pending?.abort()
  pending = undefined
  busy.value = false
}
function edit() {
  cancel()
  clearTimeout(nextMinute)
  result.value = null
  message.value = expanded.value = ''
}
function resetQuestion() {
  edit()
  question.value = ''
  input.value?.focus()
}
function choose(d: Domain) {
  if (domain.value !== d) edit()
  domain.value = d
  input.value?.focus()
}
async function submit(value?: string) {
  const text = (value ?? question.value).trim()
  if (!text) {
    input.value?.focus()
    return
  }
  edit()
  question.value = text
  const request = new AbortController()
  pending = request
  busy.value = true
  const timer = setTimeout(() => request.abort(), 15000)
  try {
    const response = await ask(text, { ...scope, domain: domain.value }, request.signal)
    if (pending !== request) return
    result.value = response
    // The server determines the Beijing minute boundary, even on a misconfigured device.
    if (response.mode === 'rule')
      nextMinute = setTimeout(
        () => {
          if (!document.hidden) recheck()
        },
        60500 - (Date.parse(response.as_of) % 60000),
      )
    counts.value = response.coverage
    offline.value = false
  } catch (e) {
    if (pending !== request) return
    if (request.signal.aborted) message.value = '查询超时，请稍后重试。'
    else if (e instanceof Error && e.message.endsWith('。')) message.value = e.message
    else offline.value = true
  } finally {
    clearTimeout(timer)
    if (pending === request) cancel()
  }
}
function enter(e: KeyboardEvent) {
  if (e.isComposing || e.shiftKey) return
  e.preventDefault()
  if (!busy.value) submit()
}
function stamp(date?: string) {
  return date?.slice(0, 16).replace('T', ' ') || '未收录'
}
function recheck() {
  if (result.value?.mode === 'rule' && !busy.value) submit()
}
onMounted(() => {
  check()
  if (backHere && lastAsk.repeat) submit()
  window.addEventListener('focus', recheck)
})
onBeforeUnmount(() => {
  cancel()
  probe.abort()
  clearTimeout(nextMinute)
  window.removeEventListener('focus', recheck)
  Object.assign(lastAsk, {
    context,
    question: question.value,
    domain: domain.value,
    repeat: Boolean(result.value),
  })
})
</script>

<template>
  <section class="ask-page">
    <div class="ask-hero">
      <div class="ask-wrap">
        <h1>资料问答</h1>
        <p>查课程笔记，核对保研时间。<wbr />点击出处回到原文。</p>
        <form class="ask-composer" @submit.prevent="submit()">
          <div class="ask-controls row">
            <RouterLink v-if="limited" class="ask-limit inline" to="/ask" aria-label="解除范围限制">
              <BookOpen v-if="file" /><CalendarDays v-else />
              <span>{{ file?.title || notice?.title || '限定资料' }}</span><X />
            </RouterLink>
            <div v-else class="ask-tabs row" aria-label="检索范围">
              <button
                v-for="(label, key) in domains"
                :key="key"
                type="button"
                :aria-pressed="domain === key"
                @click="choose(key)"
              >
                {{ label }}
              </button>
            </div>
            <span v-if="counts && !offline" class="ask-meta inline"
              ><span class="ask-dot"></span>本地检索</span
            >
          </div>
          <textarea
            ref="input"
            v-model="question"
            aria-label="输入问题"
            :placeholder="limited ? '想核对这篇资料中的什么内容？' : '输入问题，例如：UDP 首部占多少字节？'"
            rows="2"
            maxlength="500"
            @input="edit"
            @keydown.enter="enter"
          ></textarea>
          <div class="ask-submit row">
            <span v-if="question.length >= 450">{{ question.length }} / 500</span>
            <span v-else-if="limited">仅在这篇资料中查找</span>
            <span v-else-if="counts && !offline"
              >{{ counts.intro }} 门课程 · {{ counts.markdown }} 份笔记 · {{ counts.notice }} 条通知</span
            >
            <span v-else>仅检索本站已收录的资料</span>
            <button v-if="busy" class="inline action" type="button" @click="cancel">取消 <X /></button>
            <button v-else type="submit" class="inline primary">查找答案 <ArrowRight /></button>
          </div>
        </form>
      </div>
    </div>
    <div class="ask-wrap ask-content">
      <div role="status" aria-live="polite">
        <p v-if="busy" class="ask-status">正在查找证据…</p>
        <p v-else-if="message" class="ask-status">{{ message }}</p>
        <p v-else-if="offline" class="ask-status">
          本地检索服务暂不可用。可重试，或使用 <RouterLink to="/search">站内搜索</RouterLink>、<RouterLink
            to="/courses"
            >课程目录</RouterLink
          >
          和 <RouterLink to="/notices">保研通知</RouterLink>。
        </p>
        <p v-for="line in result?.missing" :key="line" class="ask-missing">{{ line }}</p>
      </div>
      <template v-if="result && result.evidence.length">
        <div class="ask-head row">
          <BookOpen v-if="result.mode === 'extractive'" /><CalendarDays v-else />
          <h2>{{ result.mode === 'rule' ? '通知核对' : '原文摘录' }}</h2>
          <span v-if="result.mode === 'rule'">北京时间 {{ stamp(result.as_of) }}</span>
          <button @click="resetQuestion" class="inline" v-else>重新提问 <CornerDownLeft /></button>
        </div>
        <article
          v-for="(item, i) in result.evidence.slice(0, result.claims.length)"
          :key="item.id"
          class="ask-answer"
        >
          <div v-if="item.state" class="notice-heading">
            <h3>{{ item.title }}</h3>
            <small>已审版本 {{ item.version }}</small>
          </div>
          <p v-if="item.note" class="notice-advice">{{ item.note }}</p>
          <p class="ask-quote">
            {{ result.claims[i].text
            }}<button
              class="ask-ref"
              :aria-expanded="expanded === item.id"
              :aria-label="'查看证据 ' + (i + 1)"
              @click="expanded = expanded === item.id ? '' : item.id"
            >
              [{{ i + 1 }}]
            </button>
          </p>
          <p v-if="expanded === item.id" class="ask-passage">{{ item.passage || item.quote }}</p>
          <template v-if="item.state">
            <p v-if="item.change" class="notice-change">变更说明　{{ item.change }}</p>
            <dl class="notice-facts">
              <div>
                <dt>报名截止</dt>
                <dd>{{ stamp(item.end) }}</dd>
              </div>
              <div>
                <dt>材料截止</dt>
                <dd>
                  {{ stamp(item.materials) }}<small v-if="item.materials"> · {{ item.material_state }}</small>
                </dd>
              </div>
              <div>
                <dt>活动年度</dt>
                <dd>{{ item.event_year ? item.event_year + ' 年' : '未核实' }}</dd>
              </div>
              <div>
                <dt>适用届别</dt>
                <dd>{{ item.cohort_year ? item.cohort_year + ' 届' : '未核实' }}</dd>
              </div>
            </dl>
            <div class="ask-dates">
              <span>发布　{{ stamp(item.posted) }}</span>
              <span>人工核对　{{ stamp(item.checked_at || item.checked) }}</span>
              <span>栏目上次成功检查　{{ stamp(item.source_last) }}</span>
            </div>
            <div class="row ask-links">
              <RouterLink :to="cite(item)" class="inline"><Link2 />站内通知</RouterLink>
              <a class="inline" :href="item.official_url" target="_blank" rel="noopener"
                >学院原文 <ArrowUpRight
              /></a>
              <a v-if="item.supplement_url" :href="item.supplement_url" target="_blank" rel="noopener"
                >补充公告</a
              >
            </div>
          </template>
          <RouterLink v-else class="ask-source inline" :to="cite(item)"
            ><Link2 /><span>{{ item.course }} · {{ item.title }}</span
            ><ArrowRight
          /></RouterLink>
        </article>
        <p v-if="result.mode === 'rule'" class="ask-note">
          以上为本站已核对的记录，申请前请查看学院原文和最新补充公告。
        </p>
        <details v-if="extra.length" class="ask-more">
          <summary>其他相关段落（{{ extra.length }}）<ChevronDown /></summary>
          <RouterLink v-for="item in extra" :key="item.id" :to="cite(item)">
            {{ item.title }} <ArrowRight />
            <p>{{ item.quote }}</p>
          </RouterLink>
        </details>
      </template>
      <template v-else-if="!busy && examples.length">
        <div class="ask-head row">
          <LibraryBig />
          <h2>试着问问</h2>
          <span>点击问题直接检索</span>
        </div>
        <button
          v-for="[subject, prompt] in examples"
          :key="prompt"
          class="ask-example"
          @click="submit(prompt)"
        >
          <span>{{ subject }}</span><strong>{{ prompt }}</strong
          ><ArrowUpRight />
        </button>
      </template>
      <p v-else-if="!busy && file" class="ask-tip">
        <Search />输入文中的概念、公式或例题条件，答案会附上对应的小节链接。
      </p>
    </div>
  </section>
</template>
