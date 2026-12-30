<script setup lang="ts">
import { sections, sectionKeys } from './directory'

defineProps<{ active: string }>()
</script>

<template>
  <nav aria-label="主导航">
    <RouterLink to="/" class="mobile" :class="{ active: active === 'home' }">首页</RouterLink>
    <RouterLink v-for="k in sectionKeys" :key="k" :to="'/' + k" :class="{ active: active === k }">
      {{ sections[k].title }}
    </RouterLink>
    <RouterLink to="/about" class="mobile">关于本站</RouterLink>
  </nav>
</template>
