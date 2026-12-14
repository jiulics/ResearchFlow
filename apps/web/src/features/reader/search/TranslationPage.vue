<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { TranslationRow } from '../correctionCache'
import { selectText } from '../selectText'
import { textDigest } from '../textDigest'
import { paragraphRange } from '../review/pageDifferences'
import PageDifferences from '../review/PageDifferences.vue'
import type { TranslationTarget } from './translationTarget'
import { translationRange } from './translationRange'

const props = defineProps<{
  ready: boolean
  visible: boolean
  row?: TranslationRow
  target?: TranslationTarget
  language: string
  page: number
  conflict: boolean
  locked: boolean
}>()
const draft = defineModel<string>({ required: true })
const field = ref<HTMLTextAreaElement>()
const hint = ref('')
const span = ref<ReturnType<typeof translationRange>>()
const hasDraft = computed(() => props.conflict || draft.value !== props.row?.translated)
const target = computed(() =>
  props.visible && props.ready && props.target?.language === props.language
    ? props.target
    : undefined,
)
const changed = '译文已更新，请重新检索。'
function showParagraph(number: number) {
  if (!field.value) return
  const range = paragraphRange(field.value.value, number)
  if (range) selectText(field.value, range.start, range.end)
}
function locate() {
  if (field.value && span.value) selectText(field.value, span.value.start, span.value.end)
}

watch(
  [target, () => props.row?.translated, () => props.row?.source_changed, hasDraft],
  async ([result, saved, stale, dirty], _, invalidate) => {
    let canceled = false
    invalidate(() => (canceled = true))
    span.value = undefined
    hint.value = ''
    if (!result) return
    if (!saved) return (hint.value = '此页已没有保存的译文，请重新检索。')
    if (stale) return (hint.value = '原文已更改，请核对本页译文后重新检索。')
    if (dirty) return (hint.value = '已保留当前草稿。检索只包含已保存的译文。')
    try {
      const digest = await textDigest(saved)
      await nextTick()
      if (canceled) return
      if (digest !== result.digest || !field.value) return (hint.value = changed)
      span.value = translationRange(field.value.value, result.phrase)
      if (!span.value) return (hint.value = '未找到这段文字，请重新检索。')
      await nextTick()
      if (!canceled) locate()
    } catch {
      if (!canceled) hint.value = '无法核对译文版本，请在本页手动查找。'
    }
  },
  { immediate: true, flush: 'post' },
)
</script>

<template>
  <small v-if="hint" role="status">{{ hint }}</small>
  <template v-if="row">
    <div class="rf-actions">
      <small>第 {{ page }} 页 · {{ language }}译文</small>
      <button v-if="span && target" class="text-button" @click="locate">定位检索词</button>
    </div>
    <textarea
      ref="field"
      v-model="draft"
      :rows="conflict ? 5 : 16"
      aria-label="校订译文"
      :readonly="locked"
    />
    <PageDifferences
      :original="row.original"
      :translated="draft"
      :page="page"
      @locate="showParagraph"
    />
  </template>
</template>

<style scoped>
@media (max-width: 860px) {
  textarea {
    max-height: clamp(100px, 24dvh, 225px);
  }
}
</style>
