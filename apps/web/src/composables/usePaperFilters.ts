import { computed, ref } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { useCatalog } from '../stores/catalog'
import type { LibraryFilters } from '../types/library'
import { canonicalFilters, matchingPapers, readStatus } from '../utils/paperFilters'

export function usePaperFilters() {
  const db = useCatalog()
  const route = useRoute()
  const router = useRouter()
  const search = ref('')
  const order = ref('recent')
  const filters = computed(() => {
    const q = route.query
    const tagIds = [q.tag ?? [], q.tags ?? []]
      .flat()
      .map(Number)
      .filter((id) => Number.isSafeInteger(id) && id > 0)
    return canonicalFilters({
      search: search.value,
      order: order.value,
      view: String(q.view || 'all'),
      project: Number(q.project) || undefined,
      folder: Number(q.folder) || undefined,
      tags: tagIds,
      author: String(q.author || ''),
      status: readStatus(String(q.status || '')),
      year_from: Number(q.year_from) || undefined,
      year_to: Number(q.year_to) || undefined,
    })
  })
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
    if (JSON.stringify(current) !== JSON.stringify(query))
      router.replace({ path: '/library', query })
  }
  const filtered = computed(() =>
    matchingPapers(deleted.value ? db.trash : db.papers, filters.value, db.folders, db.tags),
  )
  return { filters, view, project, folder, tag, deleted, navigate, apply, filtered }
}
