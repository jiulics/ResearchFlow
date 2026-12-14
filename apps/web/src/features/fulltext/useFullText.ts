import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorText } from '../../api/http'
import { readLibraryFilters } from '../../composables/usePaperFilters'
import { send } from '../shared'
import type { Page } from '../projects/models'

type Hit = {
  paper_id: number
  version_id: number
  page: number
  title: string
  ocr: boolean
  before: string
  match: string
  after: string
}
type Coverage = { papers: number; pages: number; cached: number; empty: number }
type Results = Page<Hit> & { coverage: Coverage }
type Cursor = { paper_id: number; page: number }
type Batch = { processed: number; failed: number; next: Cursor | null }

export function useFullText() {
  const route = useRoute()
  const router = useRouter()
  const scope = computed(() => readLibraryFilters(route.query))
  const query = ref('')
  const submitted = ref('')
  const result = shallowRef<Results>()
  const error = ref('')
  const progress = ref('')
  const loading = ref(false)
  const indexing = ref(false)
  const pausing = ref(false)
  const busy = computed(() => loading.value || indexing.value)
  const coverage = computed(() => result.value?.coverage)
  const extracted = ref(0)
  const remaining = computed(() => Math.max(0, (coverage.value?.pages ?? 0) - extracted.value))
  let run = 0
  onBeforeUnmount(() => {
    run++
  })

  async function search(text: string, page = 1) {
    const token = ++run
    error.value = ''
    loading.value = true
    try {
      const data = await send<Results>('/papers/fulltext/search', {
        filters: scope.value,
        q: text,
        page,
      })
      if (token !== run) return
      result.value = data
      submitted.value = text
      extracted.value = data.coverage.cached
    } catch (e) {
      if (token === run) error.value = errorText(e)
    } finally {
      if (token === run) loading.value = false
    }
  }

  function lookup(page = 1, text = query.value.trim(), keepProgress = false) {
    if (busy.value) return
    if (!keepProgress) progress.value = ''
    const params = { ...route.query, q: text || undefined, page: page === 1 ? undefined : page }
    if (router.resolve({ query: params }).fullPath === route.fullPath) return search(text, page)
    return router.replace({ query: params })
  }

  watch(
    () => route.fullPath,
    () => {
      if (route.name !== 'fulltext') return
      pausing.value = indexing.value = false
      query.value = String(route.query.q ?? '').slice(0, 200)
      const page = Number(route.query.page)
      void search(
        query.value,
        Number.isSafeInteger(page) && page > 0 && page <= 2147483647 ? page : 1,
      )
    },
    { immediate: true },
  )

  async function extract() {
    if (busy.value || !remaining.value) return
    const token = ++run
    const criteria = scope.value
    let failures = 0
    let after: Cursor | undefined
    error.value = progress.value = ''
    pausing.value = false
    indexing.value = true
    try {
      do {
        const batch: Batch = await send('/papers/fulltext/cache', { filters: criteria, after })
        if (token !== run) return
        extracted.value += batch.processed
        failures += batch.failed
        after = batch.next ?? undefined
      } while (after && !pausing.value)
      progress.value = after ? '已暂停，已提取的页面可以继续检索。' : '本轮提取完成。'
      if (failures) progress.value += ' ' + failures + ' 页未能提取，可稍后重试。'
    } catch (e) {
      if (token === run) error.value = errorText(e)
    } finally {
      if (token === run) indexing.value = false
    }
    if (token === run && !error.value) await lookup(1, query.value.trim(), true)
  }

  const page = computed({
    get: () => result.value?.page ?? 1,
    set: (n) => {
      void lookup(n, submitted.value)
    },
  })
  const library = computed(() => ({
    path: '/library',
    query: { ...route.query, q: undefined, page: undefined },
  }))
  return {
    query,
    submitted,
    page,
    result,
    error,
    progress,
    loading,
    indexing,
    pausing,
    busy,
    coverage,
    extracted,
    remaining,
    lookup,
    extract,
    library,
  }
}
