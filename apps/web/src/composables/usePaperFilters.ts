import { computed, ref } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw, type LocationQuery } from 'vue-router'
import type { LibraryFilters } from '../types/library'
import { canonicalFilters, readStatus } from '../utils/paperFilters'

export function readLibraryFilters(
  q: LocationQuery,
  search = String(q.search || '').slice(0, 1000),
  order = initialOrder(q),
) {
  const tagIds = [q.tag ?? [], q.tags ?? []]
    .flat()
    .map(Number)
    .filter((id) => Number.isSafeInteger(id) && id > 0)
  return canonicalFilters({
    search,
    order,
    view: String(q.view || 'all'),
    project: Number(q.project) || undefined,
    folder: Number(q.folder) || undefined,
    tags: tagIds,
    author: String(q.author || ''),
    status: readStatus(String(q.status || '')),
    year_from: Number(q.year_from) || undefined,
    year_to: Number(q.year_to) || undefined,
  })
}

function initialOrder(q: LocationQuery) {
  return q.order === 'title' || q.order === 'year' ? q.order : 'recent'
}

export function usePaperFilters() {
  const route = useRoute()
  const router = useRouter()
  const search = ref(String(route.query.search || '').slice(0, 1000))
  const order = ref<string>(initialOrder(route.query))
  const filters = computed(() => readLibraryFilters(route.query, search.value, order.value))
  const view = computed(() =>
    filters.value.view === 'all' && filters.value.status
      ? filters.value.status
      : filters.value.view,
  )
  const deleted = computed(() => view.value === 'trash')
  const project = computed(() => filters.value.project)
  const folder = computed(() => filters.value.folder)
  const tag = computed(() => filters.value.tag)
  function navigate(query: LocationQueryRaw = {}) {
    search.value = ''
    router.replace({ path: '/library', query })
  }
  function apply(next: LibraryFilters) {
    const { search: text, order: sort, ...query } = canonicalFilters(next)
    search.value = text
    order.value = sort
    const { search: _, order: __, ...current } = filters.value
    const hasScope = 'search' in route.query || 'order' in route.query
    if (hasScope || JSON.stringify(current) !== JSON.stringify(query))
      router.replace({
        path: '/library',
        query: hasScope
          ? { ...query, search: text || undefined, order: sort === 'recent' ? undefined : sort }
          : query,
      })
  }
  return { filters, view, project, folder, tag, deleted, navigate, apply }
}
