<script setup lang="ts">
import { ref, watch } from 'vue'
import { errorText, json } from '../../api/http'
import type { Page } from '../projects/models'
import Pager from '../projects/Pager.vue'
import type { Analysis } from './types'

type Summary = Pick<Analysis, 'id' | 'question' | 'model'> & { created_at: string }
const props = defineProps<{
  project: number | null
  selected?: number
  disabled: boolean
  revision: number
}>()
defineEmits<{ open: [id: number] }>()
const page = ref(1)
const query = ref('')
const results = ref<Page<Summary>>({ items: [], page: 1, page_size: 20, total: 0 })
const loading = ref(false)
const error = ref('')
const retry = ref(0)

watch([query, () => props.project], () => {
  page.value = 1
})
watch(
  [query, page, () => props.project, () => props.revision, retry],
  ([text, n, project], old, cleanup) => {
    const controller = new AbortController()
    const { signal } = controller
    const params = new URLSearchParams({ q: text.trim(), page: String(n) })
    if (project !== null) params.set('project_id', String(project))
    error.value = ''
    loading.value = true
    const fetchPage = async () => {
      try {
        const data = await json<Page<Summary>>('/assistant/catalog?' + params, { signal })
        if (!signal.aborted) {
          results.value = data
          page.value = data.page
        }
      } catch (e) {
        if (!signal.aborted) error.value = errorText(e)
      } finally {
        if (!signal.aborted) loading.value = false
      }
    }
    const timer = setTimeout(fetchPage, text && text !== old[0] ? 180 : 0)
    cleanup(() => {
      clearTimeout(timer)
      controller.abort()
    })
  },
  { immediate: true },
)
</script>
<template>
  <section class="rf-stack" aria-label="分析记录">
    <h2>
      分析记录
      <small>{{ results.total }}</small>
    </h2>
    <input
      v-model="query"
      type="search"
      aria-label="搜索分析记录"
      maxlength="500"
      placeholder="搜索提问或回答…"
    />
    <p v-if="error" role="alert">
      {{ error }}
      <button class="text-button" @click="retry++">重试</button>
    </p>
    <small v-else-if="loading" role="status">正在查找…</small>
    <small v-else-if="!results.items.length">
      {{ query ? '没有匹配的提问或回答。' : '还没有分析记录。' }}
    </small>
    <template v-else>
      <div class="rf-stack rf-scroll">
        <button
          v-for="item in results.items"
          :key="item.id"
          class="rf-card"
          :class="{ selected: selected === item.id }"
          :disabled="disabled"
          @click="$emit('open', item.id)"
        >
          {{ item.question }}
          <br />
          <small>{{ item.model }} · {{ item.created_at.slice(0, 10) }}</small>
        </button>
      </div>
      <Pager v-model="page" :data="results" :busy="disabled || loading" title="分析记录" />
    </template>
  </section>
</template>
