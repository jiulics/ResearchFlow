<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { json, errorText } from '../../../api/http'
import { send } from '../../shared'
import { projectQuery } from '../../projects/requests'
import { localTime, type Revision } from '../history'
import type { NoteCitation } from '../types'
import { notePath, type NoteText } from './note'
const props = defineProps<{ id: number }>()
const emit = defineEmits<{ insert: [source: NoteCitation] }>()
const versions = ref<Revision[]>([])
const version = ref(0)
const original = ref<HTMLTextAreaElement>()
const range = ref({ start: 0, end: 0 })
const length = computed(() => range.value.end - range.value.start)
const saving = ref(false)
const error = ref('')
const { data, busy, failure } = projectQuery<NoteText>(() =>
  version.value ? notePath(props.id, version.value) : '',
)
watch(version, () => {
  error.value = ''
  range.value = { start: 0, end: 0 }
})
onMounted(async () => {
  try {
    versions.value = await json<Revision[]>('/documents/' + props.id + '/versions')
    version.value = versions.value[0].version
  } catch (e) {
    error.value = errorText(e)
  }
})
function capture() {
  const el = original.value
  if (!el) return
  // Browser offsets are UTF-16 units. The local API indexes Unicode code points.
  const start = Array.from(el.value.slice(0, el.selectionStart)).length
  const count = Array.from(el.value.slice(el.selectionStart, el.selectionEnd)).length
  range.value = { start, end: start + count }
}
function selectAll() {
  original.value?.select()
  capture()
}
async function insert() {
  const current = data.value
  if (!current || busy.value || saving.value) return
  saving.value = true
  error.value = ''
  try {
    const source = await send<NoteCitation>(notePath(props.id, current.version), {
      ...range.value,
      sha256: current.sha256,
    })
    emit('insert', source)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <label class="rf-stack">
    笔记版本
    <select aria-label="笔记版本" v-model="version" :disabled="saving">
      <option v-for="item in versions" :key="item.version" :value="item.version">
        v{{ item.version }} · {{ localTime(item.created_at) }} · {{ item.title }}
      </option>
    </select>
  </label>
  <p v-if="error || failure" class="notice error" role="alert">{{ error || failure }}</p>
  <p v-if="busy" role="status">读取版本…</p>
  <template v-else-if="data">
    <div class="rf-actions">
      <strong>在原文中选取摘录</strong>
      <button v-if="data.body.length <= 4000" class="text-button" @click="selectAll">
        选中全文
      </button>
    </div>
    <textarea
      aria-label="笔记原文"
      rows="8"
      readonly
      ref="original"
      :value="data.body"
      @select="capture"
      @keyup="capture"
      @mouseup="capture"
    />
    <div class="rf-actions citation-footer">
      <small v-if="!data.body.trim()">这版笔记还没有文字。</small>
      <small v-else :class="{ excess: length > 4000 }">已选 {{ length }} / 4000 字</small>
      <button class="btn primary" :disabled="!length || length > 4000 || saving" @click="insert">
        插入来源
      </button>
    </div>
  </template>
</template>
