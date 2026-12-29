<script setup lang="ts">
import { ArrowLeft, ArrowUpRight, Bookmark, Clock3, CalendarDays } from 'lucide-vue-next'
import { display, checks, type Opportunity } from './library'
import { sections, isPast, type Entry } from './directory'
defineProps<{ row: Entry; item: Opportunity; saved: boolean }>()
defineEmits<{ toggle: []; back: [] }>()
</script>
<template>
  <button class="back inline" @click="$emit('back')"><ArrowLeft />{{ sections[row.section].title }}</button>
  <article class="article opportunity" :class="'cat-' + row.section">
    <div class="row detail-kicker">
      <component :is="sections[row.section].icon" />{{ row.org }}<span>·</span>{{ row.type }}
    </div>
    <h1>{{ row.title }}</h1>
    <div class="topic-links row">
      <RouterLink v-for="tag in row.tags" :key="tag" :to="{ path: '/search', query: { q: tag } }">{{
        tag
      }}</RouterLink>
    </div>
    <p>{{ item.summary }}</p>
    <dl v-if="item.audience || item.format || item.location">
      <template v-if="item.audience"
        ><dt>适用对象</dt>
        <dd>{{ item.audience }}</dd></template
      >
      <template v-if="item.format"
        ><dt>
          {{ row.section === 'labs' ? '招募要求' : row.section === 'competitions' ? '组队方式' : '投稿形式' }}
        </dt>
        <dd>{{ item.format }}</dd></template
      >
      <template v-if="item.location"
        ><dt>{{ row.section === 'labs' ? '工作地点' : '会议地点' }}</dt>
        <dd>{{ item.location }}</dd></template
      >
    </dl>
    <template v-if="row.dates.length">
      <h2 class="date-title inline"><CalendarDays />截止时间 <small>北京时间</small></h2>
      <div v-for="d in row.dates" :key="d.label + d.at" class="date-row" :class="{ past: isPast(d.time) }">
        <span>{{ d.label }}</span>
        <div>
          <strong>{{ display(d.time) }}</strong>
          <small v-if="d.zone !== 'Asia/Shanghai'">原时间 {{ display(d.at) }} {{ d.zone }}</small>
          <small v-else-if="d.time.length === 10">具体时刻以原文为准</small>
        </div>
        <span>{{ isPast(d.time) ? '已截止' : '未截止' }}</span>
      </div>
    </template>
    <p v-else class="open-note">
      <Clock3 />{{
        item.ongoing
          ? '主页注明长期招收，请联系课题组确认当前名额。'
          : '公告未注明截止日期，请先向发布单位确认是否仍在招募。'
      }}
    </p>
    <p class="dim" v-if="checks[item.source_key]?.failed">最近一次来源检查失败，当前显示上次核对的记录。</p>
    <p class="dim">
      <span v-if="item.posted">{{ item.posted }} 发布　</span>{{ item.checked }} 核对　申请前请查看最新原文。
    </p>
    <div class="actions row">
      <a class="inline action primary" :href="item.url" target="_blank" rel="noopener"
        >查看官网原文<ArrowUpRight
      /></a>
      <button class="inline action" :aria-pressed="saved" @click="$emit('toggle')">
        <Bookmark :fill="saved ? 'currentColor' : 'none'" />{{ saved ? '已收藏' : '收藏' }}
      </button>
      <a
        v-if="row.section === 'conferences'"
        href="https://www.ccf.org.cn/Academic_Evaluation/AI/"
        class="inline action"
        target="_blank"
        rel="noopener"
        >CCF 目录<ArrowUpRight
      /></a>
    </div>
  </article>
</template>
