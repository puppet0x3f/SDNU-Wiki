<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { marked } from 'marked'
import { X, Download } from 'lucide-vue-next'
import type { Resource } from './library'
const props = defineProps<{ file: Resource }>()
defineEmits(['close'])
const el = ref<HTMLDialogElement>()
const html = ref('')
onMounted(() => el.value?.showModal())
watch(
  () => props.file,
  async (file, _, cleanup) => {
    const controller = new AbortController()
    cleanup(() => controller.abort())
    try {
      const res = await fetch(file.path, { signal: controller.signal })
      if (!res.ok) throw Error()
      const raw = await res.text()
      if (!raw.startsWith('# ')) throw Error()
      html.value = marked.parse(raw.replaceAll('<', '&lt;'), { async: false })
    } catch {
      html.value = '资料暂时无法读取，请稍后重试。'
    }
  },
  { immediate: true },
)
</script>
<template>
  <dialog ref="el" @close="$emit('close')" @click.self="el?.close()" aria-label="在线阅读">
    <section>
      <header class="row">
        <span>{{ file.type }} / SDNU Wiki</span
        ><a class="inline" :href="file.path" :download="file.title + '.md'"><Download />下载</a
        ><button class="icon" aria-label="关闭" @click="el?.close()"><X /></button>
      </header>
      <article class="prose" v-html="html || '正在加载…'"></article>
    </section>
  </dialog>
</template>
