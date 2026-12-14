<script setup lang="ts">
import type { Evidence } from './types'
defineProps<{ items: Evidence[] }>()
</script>
<template>
  <div v-if="items.length" class="rf-stack">
    <h2>
      引用来源
      <small>{{ items.length }}</small>
    </h2>
    <details v-for="(item, i) in items" :key="i" class="rf-card">
      <summary>[{{ i + 1 }}] {{ item.label }}</summary>
      <p class="rf-text-body">{{ item.text }}</p>
      <RouterLink v-if="item.path" :to="item.path">打开来源 →</RouterLink>
    </details>
  </div>
</template>
<style scoped>
summary {
  cursor: pointer;
  font-weight: 600;
}
p {
  margin: 12px 0;
}
</style>
