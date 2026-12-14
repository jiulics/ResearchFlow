<script setup lang="ts">
import { computed } from 'vue'
import InlineAsset from './InlineAsset.vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import katex from 'katex'
import 'katex/dist/katex.min.css'
const props = defineProps<{ body: string }>()
const sections = computed(() =>
  props.body.split(/(^!\[[^\]\n]*\]\(rf-image:\d+\)$)/gm).map((part) => {
    const img = part.match(/^!\[([^\]\n]*)\]\(rf-image:(\d+)\)$/)
    return img
      ? { id: Number(img[2]), caption: img[1], html: '' }
      : { id: 0, caption: '', html: render(part) }
  }),
)
function render(part: string) {
  const math: string[] = []
  const source = part.replace(/(\$\$|\$)([^$]+?)\1/g, (_, delimiter, tex) => {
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
}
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
