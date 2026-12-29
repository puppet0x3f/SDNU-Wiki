<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { now } from './library'
import { isPast, type Entry } from './directory'

const props = defineProps<{ items: Entry[] }>()
const events = computed(() =>
  props.items
    .flatMap((row) => row.dates.map((d) => ({ ...d, row })))
    .sort((a, b) => a.time.localeCompare(b.time)),
)
const months = computed(() => [...new Set(events.value.map((e) => e.time.slice(0, 7)))])
const initial = computed(() =>
  (events.value.find((e) => !isPast(e.time)) || events.value.at(-1))?.time.slice(0, 7),
)
const picked = ref(''),
  day = ref('')
const month = computed(() => (months.value.includes(picked.value) ? picked.value : initial.value || ''))
const index = computed(() => months.value.indexOf(month.value))
const calendar = computed(() => {
  if (!month.value) return []
  const [year, m] = month.value.split('-').map(Number)
  const leading = (new Date(year, m - 1, 1).getDay() + 6) % 7
  return Array.from({ length: leading + new Date(year, m, 0).getDate() }, (_, idx) =>
    idx < leading ? '' : month.value + '-' + String(idx - leading + 1).padStart(2, '0'),
  )
})
const nodes = computed(() => events.value.filter((e) => e.time.startsWith(month.value)))
const days = computed(() => new Set(nodes.value.map((e) => e.time.slice(0, 10))))
const visible = computed(() => {
  if (day.value) return nodes.value.filter((d) => d.time.startsWith(day.value))
  const future = nodes.value.filter((d) => !isPast(d.time))
  return (future.length ? future : nodes.value).slice(0, 3)
})
watch(days, (v) => {
  if (!v.has(day.value)) day.value = ''
})
function change(diff: number) {
  picked.value = months.value[index.value + diff]
  day.value = ''
}
</script>
<template>
  <section v-if="month" class="agenda">
    <div class="row agenda-head">
      <h2>截止日历</h2>
      <div class="row month-switch">
        <button class="icon" :disabled="index <= 0" aria-label="上一个有日程的月份" @click="change(-1)">
          <ChevronLeft />
        </button>
        <strong>{{ month.slice(0, 4) }} 年 {{ Number(month.slice(-2)) }} 月</strong>
        <button
          class="icon"
          :disabled="index === months.length - 1"
          aria-label="下一个有日程的月份"
          @click="change(1)"
        >
          <ChevronRight />
        </button>
      </div>
    </div>
    <div class="calendar">
      <span class="dow" v-for="w in '一二三四五六日'" :key="w">{{ w }}</span>
      <template v-for="(ymd, i) in calendar" :key="i">
        <button
          v-if="days.has(ymd)"
          :aria-pressed="day === ymd"
          :aria-label="ymd + ' 截止安排'"
          :class="{ past: ymd < now.slice(0, 10) }"
          @click="day = day === ymd ? '' : ymd"
        >
          {{ Number(ymd.slice(-2)) }}
        </button>
        <span v-else :class="{ today: ymd === now.slice(0, 10) }">{{
          ymd ? Number(ymd.slice(-2)) : ''
        }}</span>
      </template>
    </div>
    <div class="agenda-sub row">
      <span
        >{{
          day
            ? Number(day.slice(-2)) + ' 日截止'
            : nodes.some((d) => !isPast(d.time))
              ? '本月待截止'
              : '本月已截止'
        }}
        · 北京时间</span
      >
      <button v-if="day" @click="day = ''">显示本月</button>
    </div>
    <RouterLink class="ag-event row" v-for="e in visible" :key="e.row.path + e.label" :to="e.row.path">
      <time :datetime="e.time">{{ e.time.slice(5, 10).replace('-', '/') }}</time>
      <span
        >{{ e.row.section === 'conferences' ? e.row.org : e.row.title.split(' · ')[0] }} · {{ e.label }}</span
      >
    </RouterLink>
  </section>
</template>
