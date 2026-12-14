<script setup lang="ts">
import { ref, watch } from 'vue'
import { json, errorText } from '../../api/http'
import { useSearch } from '../projects/requests'
import type { Page } from '../projects/models'
import Pager from '../projects/Pager.vue'
const props = defineProps<{ label: string; project?: number | null; disabled?: boolean }>()
const checked = defineModel<number[]>({ required: true })
const open = ref(false)
const busy = ref(false)
const error = ref('')
const page = ref(1)
const { input, query } = useSearch()
const data = ref<Page<{ id: number; title: string; year: number | null }>>()

watch(
  [query, () => props.project],
  () => {
    page.value = 1
  },
  { flush: 'sync' },
)
watch(
  [open, page, query, () => props.project],
  async ([show, value, search, project], _, cleanup) => {
    if (!show) return
    const request = new AbortController()
    cleanup(() => request.abort())
    busy.value = true
    error.value = ''
    try {
      const response = await json<NonNullable<typeof data.value>>('/papers/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: request.signal,
        body: JSON.stringify({ page: value, filters: { search, project } }),
      })
      if (!request.signal.aborted) data.value = response
    } catch (e) {
      if (!request.signal.aborted) error.value = errorText(e)
    } finally {
      if (!request.signal.aborted) busy.value = false
    }
  },
)
</script>
<template>
  <details class="paper-chooser" @toggle="open = ($event.currentTarget as HTMLDetailsElement).open">
    <summary>{{ label }} · {{ checked.length }}</summary>
    <div class="rf-stack" v-if="open">
      <input
        v-model="input"
        aria-label="查找可选文献"
        placeholder="题名、作者或 DOI"
        maxlength="1000"
      />
      <small role="alert" v-if="error">{{ error }}</small>
      <small aria-live="polite" v-else-if="busy">检索中…</small>
      <template v-else-if="data">
        <small v-if="!data.total">未找到文献</small>
        <div class="options" :key="data.page">
          <label v-for="item in data.items" :key="item.id">
            <input
              type="checkbox"
              :aria-label="item.title"
              :value="item.id"
              v-model="checked"
              :disabled="disabled"
            />
            <span>
              {{ item.title }}
              <small v-if="item.year">· {{ item.year }}</small>
            </span>
          </label>
        </div>
        <Pager v-model="page" :data="data" :busy="busy" title="可选文献" />
      </template>
      <div class="rf-actions" v-if="checked.length">
        <slot />
        <button type="button" class="text-button" :disabled="disabled" @click="checked = []">
          清空文献选择
        </button>
      </div>
    </div>
  </details>
</template>
<style scoped>
summary {
  cursor: pointer;
  color: var(--body);
  font-weight: 600;
}
.rf-stack {
  margin-top: 10px;
  gap: 8px;
}
.options {
  display: grid;
  max-height: 32vh;
  overflow: auto;
  gap: 7px;
}
.options label {
  display: flex;
  align-items: baseline;
  gap: 7px;
  cursor: pointer;
}
</style>
