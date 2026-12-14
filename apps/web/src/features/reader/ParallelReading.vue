<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import PassageNote from './PassageNote.vue'
import { findPassage, type Citation, type NoteContext } from './passageNote'
import { LocateFixed, TriangleAlert } from '@lucide/vue'
import { json, errorText } from '../../api/http'
import type { Mark } from './pdf'
import { anchor, columnNames, layoutNames, issues, parallelText, type Layout } from './parallel'
import './parallel.css'

const props = defineProps<{
  base: string
  page: number
  source: string
  busy: boolean
  readOnly: boolean
  enabled: boolean
  note: NoteContext
  dirty: boolean
  reference?: Citation
}>()
const draft = defineModel<string>({ required: true })
const emit = defineEmits<{ locate: [mark: Mark]; translate: []; edit: []; clear: [] }>()
const layout = ref<Layout>()
const failure = ref('')
const active = ref<number>()
const region = ref<HTMLElement>()
const moved = ref(false)
const url = computed(() => props.base + '/paragraphs/' + props.page)
const pairs = computed(() => parallelText(layout.value?.items || [], props.source, draft.value))
const review = computed(
  () =>
    layout.value?.items.map((p, i) =>
      pairs.value.length ? issues(p.original, pairs.value[i]) : [],
    ) || [],
)
const remaining = computed(() => review.value.filter((group) => group.length).length)

watch(
  url,
  async (current, _, cleanup) => {
    const control = new AbortController()
    cleanup(() => control.abort())
    layout.value = undefined
    active.value = undefined
    failure.value = ''
    try {
      const page = await json<Layout>(current, { signal: control.signal })
      if (current === url.value) layout.value = page
    } catch (e) {
      if (!control.signal.aborted) failure.value = errorText(e)
    }
  },
  { immediate: true },
)

function scrollToSource() {
  const card = region.value?.querySelector('.passage.active')
  card?.scrollIntoView({ block: 'center' })
}

watch([layout, () => props.reference], async ([page, reference], _, cleanup) => {
  moved.value = false
  if (!page || !reference) return
  let cancelled = false
  cleanup(() => {
    cancelled = true
  })
  const index = await findPassage(page.items, reference)
  if (cancelled) return
  if (index < 0) {
    active.value = undefined
    emit('clear')
    moved.value = true
    return
  }
  locate(index)
  await nextTick()
  if (!cancelled) scrollToSource()
})
watch(
  () => pairs.value.length,
  () => {
    if (props.reference && active.value !== undefined) nextTick(scrollToSource)
  },
)

function locate(index: number) {
  if (!layout.value) return
  active.value = index
  emit('locate', anchor(layout.value.items[index], props.page, index))
}
function revise(i: number, event: Event) {
  const content = [...pairs.value]
  const target = event.target as HTMLTextAreaElement
  content[i] = target.value.replace(/\n\s*\n/g, '\n')
  draft.value = content.join('\n\n')
}
</script>
<template>
  <section ref="region" class="paragraphs" aria-label="段落精读">
    <p v-if="failure" class="notice error">{{ failure }}</p>
    <small v-else-if="!layout">正在分析版面…</small>
    <template v-else>
      <div class="section-head">
        <strong>PDF #{{ layout.version_id }} · 第 {{ page }} 页</strong>
        <small>{{ layoutNames[layout.layout] }} · {{ layout.items.length }} 段</small>
      </div>
      <p v-if="moved" class="notice warning" role="status">
        已打开笔记引用的页面，原段落已变化或有多处匹配。请对照笔记中的原文核对。
      </p>
      <p v-if="!layout.items.length" class="footnote">
        这页没有可提取的正文，请在「文字」中使用本地 OCR。
      </p>
      <template v-else>
        <p v-if="source && !pairs.length" class="notice warning">
          原文或段落数量不一致，无法逐段对应。
          <button class="text-button" @click="emit('edit')">查看整页译文</button>
        </p>
        <small v-if="remaining" class="review-count" aria-live="polite">
          {{ remaining }} 段标记待核对
        </small>
        <small>分段翻译会按段请求已配置的模型。请对照 PDF 核对阅读顺序和公式。</small>
        <button class="btn primary" :disabled="busy || !enabled" @click="emit('translate')">
          {{ source ? '重新分段翻译' : '分段翻译' }}
        </button>
        <article
          v-for="(part, i) in layout.items"
          :key="i"
          class="passage"
          :class="{ active: active === i }"
        >
          <div class="section-head">
            <strong>{{ columnNames[part.column] }} 第 {{ i + 1 }} 段</strong>
            <button v-if="part.rects.length" class="text-button" @click="locate(i)">
              <LocateFixed />
              定位原文
            </button>
            <small v-else>{{ active === i ? '笔记原文 · 侧栏定位' : '仅页码定位' }}</small>
          </div>
          <p class="passage-source">{{ part.original }}</p>
          <template v-if="pairs.length">
            <label>
              <small>译文</small>
              <textarea
                :value="pairs[i]"
                :disabled="busy"
                :readonly="readOnly"
                :aria-label="'校订第 ' + (i + 1) + ' 段'"
                rows="3"
                @input="revise(i, $event)"
              />
            </label>
            <div v-if="review[i]?.length" class="review" role="status">
              <strong>
                <TriangleAlert />
                请核对标记
              </strong>
              <p v-for="note in review[i]" :key="note">{{ note }}</p>
            </div>
            <PassageNote
              :context="note"
              :layout="layout"
              :index="i"
              :translation="pairs[i]"
              :disabled="busy"
              :dirty="dirty"
            />
          </template>
        </article>
      </template>
    </template>
  </section>
</template>
