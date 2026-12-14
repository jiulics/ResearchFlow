<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { Upload } from '@lucide/vue'
import { errorText } from '../../../api/http'
import type { Glossary } from './cache'
import { combine, exportTerms, limit, readTerms, review, type ImportPreview } from './terms'
import { original, preview, edit, conflict } from './useGlossary'
import TermReview from './TermReview.vue'

const props = defineProps<{ entry: Glossary; disabled: boolean }>()
const file = ref<HTMLInputElement>()
const failure = ref('')
const pending = ref(false)
const draft = computed(() => props.entry.preview)
const merged = computed(() => (draft.value ? combine(original(props.entry), draft.value) : ''))
const invalid = computed(() => (draft.value?.tsv ? review(draft.value.text, true) : undefined))
const audit = computed(() => review(merged.value))
let active = true
onBeforeUnmount(() => {
  active = false
})

async function read(input: HTMLInputElement) {
  const source = input.files?.[0]
  if (!source) return
  input.value = ''
  failure.value = ''
  pending.value = true
  try {
    const candidate = await readTerms(source)
    if (active && !props.disabled) preview(props.entry, candidate)
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    pending.value = false
  }
}
function revise(change: Partial<ImportPreview>) {
  if (draft.value) preview(props.entry, { ...draft.value, ...change })
}
function accept() {
  const text = merged.value
  preview(props.entry, undefined)
  edit(props.entry, text)
}
</script>
<template>
  <template v-if="!draft">
    <input
      type="file"
      ref="file"
      hidden
      aria-label="术语文件"
      accept=".txt,.tsv"
      @change="read($event.target as HTMLInputElement)"
    />
    <button class="btn" :disabled="disabled || pending" @click="file?.click()">
      <Upload />
      导入 TXT / TSV
    </button>
    <small v-if="failure" role="alert" class="notice error">{{ failure }}</small>
  </template>
  <section v-else class="rf-stack term-import" aria-label="术语导入预览">
    <strong>导入预览 · {{ draft.name }}</strong>
    <select
      aria-label="导入方式"
      :disabled="disabled"
      :value="draft.replace ? 'replace' : 'append'"
      @change="revise({ replace: ($event.target as HTMLSelectElement).value === 'replace' })"
    >
      <option value="append">追加至当前内容</option>
      <option value="replace">替换全文</option>
    </select>
    <textarea
      aria-label="导入文本"
      :value="draft.text"
      :readonly="disabled"
      rows="4"
      @input="revise({ text: ($event.target as HTMLTextAreaElement).value })"
    />
    <small v-if="invalid?.invalid" class="notice error" role="alert">
      TSV 共 {{ invalid.invalid }} 行需要校订。第
      {{ invalid.malformed[0] }} 行需要两列，请用一个制表符分隔术语和译法。
    </small>
    <TermReview :audit="audit" :prefix="draft.replace ? '替换后' : '合并后'" />
    <div class="rf-actions">
      <button
        class="btn"
        :disabled="disabled || !draft.text.trim() || !!invalid?.invalid || audit.count > limit"
        @click="accept"
      >
        采用预览
      </button>
      <button class="text-button" :disabled="disabled" @click="preview(entry, undefined)">
        取消导入
      </button>
      <button
        v-if="entry.blocked || conflict(entry)"
        class="text-button"
        @click="exportTerms(entry.id, merged, true)"
      >
        导出预览
      </button>
    </div>
    <small>采用预览后可继续校订，保存后生效。</small>
  </section>
</template>
<style scoped>
.term-import {
  width: 100%;
  border-left: 3px solid var(--blue);
  padding: 6px 0 6px 10px;
  overflow-wrap: anywhere;
  min-width: 0;
}
</style>
