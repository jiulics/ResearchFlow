<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { projectQuery } from '../../projects/requests'
import type { NoteSelection } from '../types'
import { notePath, locate, type NoteText } from './note'
const props = defineProps<{ selection: NoteSelection }>()
const hit = ref<HTMLElement>()
const { data, busy, failure } = projectQuery<NoteText>(() =>
  notePath(props.selection.id, props.selection.version),
)
const passage = computed(() => (data.value ? locate(data.value, props.selection) : undefined))
watch(hit, (el) => el?.scrollIntoView({ block: 'center' }), { flush: 'post' })
</script>
<template>
  <article class="rf-stack citation-content">
    <p v-if="busy" role="status">正在核对笔记版本…</p>
    <p v-else-if="failure" role="alert" class="notice error">{{ failure }}</p>
    <p v-else-if="!passage || !data" role="alert" class="notice error">
      选区与笔记版本不匹配，请核对来源。
    </p>
    <template v-else>
      <h2>{{ data.title }}</h2>
      <small>只读原文 · v{{ data.version }} · 版本校验通过</small>
      <pre>{{passage.before}}<mark ref="hit">{{passage.selected}}</mark>{{passage.after}}</pre>
      <code>SHA-256 {{ data.sha256 }}</code>
    </template>
  </article>
</template>
<style scoped>
pre {
  max-height: 55dvh;
  overflow: auto;
  padding: 16px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font: inherit;
  background: var(--soft);
  color: var(--ink);
  border-radius: 10px;
}
mark {
  background: #ffe58f;
  color: #27210f;
}
code {
  font-size: 12px;
  color: var(--muted);
  user-select: all;
}
</style>
