import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorText } from '../../api/http'
import { readLibraryFilters } from '../../composables/usePaperFilters'
import { send } from '../shared'
import { restore, remember, type Results, type Search, type Source } from './searchState'

type Cursor = { paper_id: number; page: number }
type Batch = { processed: number; failed: number; next: Cursor | null }

export function useFullText() {
  const route = useRoute()
  const router = useRouter()
  const scope = computed(() => readLibraryFilters(route.query))
  const state = shallowRef<Search>(restore(route.query, scope.value))
  const translated = computed(() => state.value.source === 'translation')
  const query = ref('')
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
  let progressScope = ''
  onBeforeUnmount(() => {
    run++
  })

  async function search(input: Search) {
    const token = ++run
    const { source, language, q, page } = input
    error.value = ''
    loading.value = true
    result.value = undefined
    state.value = input
    query.value = q
    remember(scope.value, input)
    try {
      const data = await send<Results>('/papers/fulltext/search', {
        filters: scope.value,
        q,
        page,
        ...(source === 'translation' ? { source, language } : {}),
      })
      if (token !== run) return
      result.value = data
      extracted.value = data.coverage.cached
    } catch (e) {
      if (token === run) error.value = errorText(e)
    } finally {
      if (token === run) loading.value = false
    }
  }

  function lookup(change: Partial<Search> = {}, keepProgress = false) {
    if (indexing.value) return
    if (!keepProgress) progress.value = ''
    const next = { ...state.value, page: 1, q: query.value.trim(), ...change }
    const params = {
      ...route.query,
      source: next.source,
      language: next.language,
      q: next.q || undefined,
      page: next.page === 1 ? undefined : next.page,
    }
    if (router.resolve({ query: params }).fullPath === route.fullPath) return search(next)
    return router.replace({ query: params })
  }

  function choose(source: Source, language = state.value.language) {
    if (source !== state.value.source || language !== state.value.language)
      void lookup({ source, language })
  }

  watch(
    () => route.fullPath,
    () => {
      if (route.name !== 'fulltext') return
      pausing.value = indexing.value = false
      const input = restore(route.query, scope.value)
      const current = JSON.stringify(scope.value)
      if (input.source === 'translation' || current !== progressScope) progress.value = ''
      progressScope = current
      void search(input)
    },
    { immediate: true },
  )

  async function extract() {
    if (busy.value || translated.value || !remaining.value) return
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
    if (token === run && !error.value) await lookup({}, true)
  }

  const page = computed({
    get: () => result.value?.page ?? 1,
    set: (page) => {
      void lookup({ page, q: state.value.q })
    },
  })
  const library = computed(() => ({ path: '/library', query: { ...scope.value } }))
  return {
    query,
    state,
    translated,
    choose,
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
