<script setup lang="ts">
import { limit, type review } from './terms'
defineProps<{ audit: ReturnType<typeof review>; prefix?: string }>()
</script>

<template>
  <small :class="{ 'notice error': audit.count > limit }">
    {{ prefix }} {{ audit.count }} / {{ limit }} 字 · {{ audit.pairs }} 条术语 · 自由文本
    {{ audit.free }} 行
  </small>
  <details v-if="audit.messages.length" class="term-warnings" open>
    <summary>重复 {{ audit.duplicates }} 条 · 译法冲突 {{ audit.conflicts }} 条</summary>
    <ul>
      <li v-for="message in audit.messages" :key="message">{{ message }}</li>
    </ul>
  </details>
</template>

<style scoped>
.term-warnings {
  font-size: 13px;
  line-height: 1.6;
  color: var(--body);
  overflow-wrap: anywhere;
}
.term-warnings ul {
  margin: 4px 0;
  max-height: 8rem;
  overflow: auto;
  padding-left: 18px;
}
</style>
