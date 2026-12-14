<script setup lang="ts">
import { computed } from 'vue'
import InlineAsset from './InlineAsset.vue'
import { preview } from './markdown'
import 'katex/dist/katex.min.css'
const props = defineProps<{ body: string }>()
const sections = computed(() => preview(props.body))
</script>
<template>
  <article class="rf-preview">
    <template v-for="(part, i) in sections" :key="i + '-' + part.id">
      <InlineAsset v-if="part.id" :id="part.id" :caption="part.caption" />
      <div v-else v-html="part.html" />
    </template>
  </article>
</template>
<style scoped>
.rf-preview {
  line-height: 1.85;
  overflow: auto;
  font-size: 15px;
  color: var(--body);
}
.rf-preview :deep(:is(h1, h2, h3)) {
  color: var(--ink);
  font-size: 1.1em;
  font-weight: 650;
  line-height: 1.5;
}
.rf-preview :deep(:is(h1, h2, h3, ul, p, blockquote, pre)) {
  display: block;
  margin: 0 0 14px;
}
.rf-preview :deep(:is(pre, blockquote)) {
  padding: 12px;
  background: var(--soft);
  white-space: pre-wrap;
  border-radius: 6px;
}
.rf-preview :deep(blockquote) {
  border-left: 3px solid var(--blue);
}
.rf-preview :deep(blockquote p:last-child) {
  margin: 0;
}
.rf-preview :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0 22px;
  font-variant-numeric: tabular-nums;
  font-size: 14px;
}
.rf-preview :deep(th) {
  color: var(--ink);
  background: var(--soft);
  font-weight: 600;
}
.rf-preview :deep(tr:hover td) {
  background: var(--tint);
}
.rf-preview :deep(td),
.rf-preview :deep(th) {
  border-bottom: 1px solid var(--edge);
  padding: 7px 12px;
  overflow-wrap: normal;
}
.rf-preview :deep(figcaption) {
  font-size: 13px;
  color: var(--body);
}
</style>
