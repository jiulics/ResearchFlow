<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import katex from 'katex'
import 'katex/dist/katex.min.css'
const props = defineProps<{ body: string }>()
const html = computed(() => {
  const math: string[] = []
  const source = props.body.replace(/(\$\$|\$)([^$]+?)\1/g, (_, delimiter, tex) => {
    const key = 'RFMATH' + math.length + 'END'
    math.push(
      katex.renderToString(tex, {
        throwOnError: false,
        trust: false,
        displayMode: delimiter === '$$',
      }),
    )
    return key
  })
  const safe = DOMPurify.sanitize(marked.parse(source, { async: false }), {
    FORBID_TAGS: ['img', 'video', 'audio', 'source', 'style', 'svg', 'form', 'input'],
    FORBID_ATTR: ['style', 'srcset'],
  })
  return safe.replace(/RFMATH(\d+)END/g, (key, index) => math[index] || key)
})
</script>
<template><article class="rf-preview" v-html="html" /></template>
<style scoped>
.rf-preview {
  line-height: 1.85;
  overflow: auto;
  font-size: 15px;
}
.rf-preview :deep(:is(h1, h2, h3, ul, p, blockquote, pre)) {
  display: block;
  margin: 0 0 14px;
}
.rf-preview :deep(:is(pre, blockquote)) {
  padding: 12px;
  background: var(--soft);
  white-space: pre-wrap;
}
.rf-preview :deep(td),
.rf-preview :deep(th) {
  border: 1px solid var(--edge);
  padding: 6px 10px;
}
</style>
