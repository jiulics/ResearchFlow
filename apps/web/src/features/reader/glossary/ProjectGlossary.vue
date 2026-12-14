<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Download } from '@lucide/vue'
import { edit, conflict, original, resolve } from './useGlossary'
import { exportTerms, limit, review } from './terms'
import type { Glossary } from './cache'
import TermReview from './TermReview.vue'
import ImportTerms from './ImportTerms.vue'
import QuickTerm from './QuickTerm.vue'

const props = defineProps<{ entry: Glossary; selection?: string; disabled: boolean }>()
const emit = defineEmits<{ save: []; reload: [] }>()
const text = computed(() => original(props.entry))
const audit = computed(() => review(text.value))
const changed = computed(() => !!props.entry.saved && text.value !== props.entry.saved.body)
const stale = computed(() => conflict(props.entry))
const locked = computed(
  () =>
    props.disabled ||
    !!props.entry.pending ||
    props.entry.blocked ||
    !props.entry.saved ||
    stale.value,
)

const editor = ref<HTMLTextAreaElement>()
function locate(number: number) {
  const field = editor.value
  if (!field) return
  const lines = field.value.split('\n')
  const offset = lines.slice(0, number - 1).reduce((total, line) => total + line.length + 1, 0)
  field.focus()
  field.setSelectionRange(offset, offset + lines[number - 1].length)
}
const compare = ref(false)
watch(changed, (value) => {
  if (!value) compare.value = false
})

function resume() {
  resolve(props.entry, true)
  compare.value = true
}

function submit() {
  if (audit.value.conflicts && !confirm('同一术语有多种译法，仍按当前内容保存吗？')) return
  emit('save')
}
</script>
<template>
  <small v-if="entry.preview">导入前的内容</small>
  <small v-else>可用「术语 = 译法」、两列 TSV 或自由文本。</small>
  <textarea
    aria-label="项目术语内容"
    ref="editor"
    :value="text"
    :readonly="locked || !!entry.preview"
    :rows="entry.preview ? 2 : 5"
    placeholder="例如  precision = 精确率"
    @input="edit(entry, ($event.target as HTMLTextAreaElement).value)"
  />
  <small v-if="entry.pending" role="status">
    {{ entry.pending === 'load' ? '正在读取术语…' : '正在保存术语…' }}
  </small>
  <small v-if="entry.error" role="alert" class="notice error">{{ entry.error }}</small>
  <small v-if="entry.volatile" role="alert">本标签页无法暂存术语草稿，离开前请保存或导出。</small>
  <template v-if="stale && entry.saved">
    <small class="notice warning" role="alert">
      其他窗口已更新项目术语。上方保留了你的草稿，请与最新内容核对。
    </small>
    <textarea readonly :value="entry.saved.body" rows="5" aria-label="最新项目术语" />
    <div class="rf-actions">
      <button class="btn" :disabled="disabled || !!entry.pending || entry.blocked" @click="resume">
        用草稿继续编辑
      </button>
      <button
        class="text-button"
        :disabled="disabled || !!entry.pending || entry.blocked"
        @click="resolve(entry, false)"
      >
        采用最新内容
      </button>
    </div>
  </template>
  <small v-else-if="entry.message && !entry.preview" role="status">{{ entry.message }}</small>
  <small v-else-if="changed && !entry.preview">草稿未保存，翻译沿用已保存术语。</small>
  <template v-if="!stale && changed && entry.saved?.body">
    <button class="text-button" :aria-expanded="compare" @click="compare = !compare">
      {{ compare ? '收起已保存术语' : '对照已保存术语' }}
    </button>
    <textarea
      v-if="compare"
      readonly
      :value="entry.saved.body"
      rows="4"
      aria-label="已保存术语正文"
    />
  </template>
  <TermReview v-if="!entry.preview" :audit="audit" />
  <div class="rf-actions">
    <QuickTerm
      v-if="!entry.preview"
      :entry="entry"
      :selection="selection"
      :disabled="locked"
      @locate="locate"
    />
    <ImportTerms v-if="!entry.quick" :entry="entry" :disabled="locked" />
    <button v-if="entry.saved" class="btn" @click="exportTerms(entry.id, entry.saved.body)">
      <Download />
      导出已保存术语
    </button>
    <button v-if="changed" class="text-button" @click="exportTerms(entry.id, text, true)">
      导出草稿
    </button>
  </div>
  <div class="rf-actions">
    <button
      class="btn primary"
      :disabled="locked || !changed || !!entry.quick || !!entry.preview || audit.count > limit"
      @click="submit"
    >
      保存项目术语
    </button>
    <button class="text-button" :disabled="disabled || !!entry.pending" @click="emit('reload')">
      重新读取
    </button>
    <button
      v-if="changed && !stale && !entry.preview"
      class="text-button"
      :disabled="locked"
      @click="resolve(entry, false)"
    >
      放弃草稿
    </button>
  </div>
</template>
