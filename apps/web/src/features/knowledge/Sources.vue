<script setup lang="ts">
import { ref } from 'vue'
import NoteDialog from './citations/NoteDialog.vue'
import type { DocumentEvidence, NoteCitation } from './types'
defineProps<{ items: DocumentEvidence[] }>()
const active = ref<NoteCitation>()
function isNote(item: DocumentEvidence): item is NoteCitation {
  return item.kind === 'note' && 'sha256' in item && 'version' in item
}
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
      <RouterLink v-if="isNote(item)" :to="item.path" custom v-slot="{ href }">
        <a :href="href" @click.exact.prevent="active = item">查看笔记原文</a>
      </RouterLink>
      <RouterLink v-else-if="item.path" :to="item.path">
        {{ item.kind === 'job' ? '查看训练任务' : '打开来源 →' }}
      </RouterLink>
    </details>
    <NoteDialog v-if="active" :selection="active" @close="active = undefined" />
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
