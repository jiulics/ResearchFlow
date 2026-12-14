<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Download } from '@lucide/vue'
import { errorText, HttpError } from '../../api/http'
import { download } from '../shared'
import type { TranslationRow } from './correctionCache'

const props = defineProps<{
  base: string
  language: string
  title: string
  rows: TranslationRow[]
  dirty: boolean
  saving: boolean
}>()
const emit = defineEmits<{ refresh: [] }>()
const format = ref('paired')
const busy = ref(false)
const failure = ref('')
const changed = computed(() => props.rows.filter((row) => row.source_changed))
const count = computed(() => props.rows.length - changed.value.length)
const label = computed(() => {
  if (busy.value) return '正在生成…'
  if (changed.value.length) return count.value ? '仅导出匹配的 ' + count.value + ' 页' : '等待重译'
  return props.dirty ? '导出已保存版本' : '导出已译页'
})
watch(
  () => props.rows,
  () => {
    failure.value = ''
  },
)

async function exportFile() {
  if (busy.value || !count.value) return
  busy.value = true
  failure.value = ''
  const query = new URLSearchParams({ language: props.language, format: format.value })
  if (changed.value.length) query.set('current_only', 'true')
  const suffix = format.value === 'paired' ? 'pdf' : format.value
  try {
    await download(
      props.base + '/export?' + query,
      props.title + '-' + props.language + '.' + suffix,
    )
  } catch (error) {
    failure.value = errorText(error)
    if (error instanceof HttpError && error.status === 409) emit('refresh')
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <small v-if="changed.length" role="status">
    第
    {{
      changed
        .slice(0, 4)
        .map((row) => row.page)
        .join('、')
    }}
    页{{
      changed.length > 4 ? '等 ' + changed.length + ' 页' : ''
    }}原文有更新，续译全文后可一起导出。
  </small>
  <small v-if="dirty">导出使用已保存的译文。要包含当前草稿，请先保存校订。</small>
  <div class="rf-actions">
    <select v-model="format" :disabled="busy" aria-label="导出文件类型">
      <option value="paired">原文与译文 PDF</option>
      <option value="docx">双语 Word</option>
      <option value="pdf">译文 PDF</option>
      <option value="md">双语 Markdown</option>
      <option value="txt">双语文本</option>
    </select>
    <button class="btn" :disabled="busy || saving || !count" @click="exportFile">
      <Download />
      {{ label }}
    </button>
  </div>
  <small v-if="failure" class="notice error" role="alert">{{ failure }}</small>
</template>
