<script setup lang="ts">
import { Sun, Moon, Monitor, ChevronDown } from 'lucide-vue-next'

const theme = defineModel<string>({ required: true })
</script>

<template>
  <label class="theme-switch row">
    <Sun v-if="theme === 'light'" /><Moon v-else-if="theme === 'dark'" /><Monitor v-else />
    <span>{{ theme === 'light' ? '浅色' : theme === 'dark' ? '深色' : '自动' }}</span>
    <ChevronDown />
    <select v-model="theme" aria-label="阅读主题">
      <option value="auto">跟随系统</option>
      <option value="light">浅色</option>
      <option value="dark">深色</option>
    </select>
  </label>
</template>
