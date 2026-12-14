import { computed, ref } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { useCatalog } from '../stores/catalog'
import type { LibraryFilters } from '../types/library'
import { descendants } from '../utils/folders'

export function usePaperFilters() {
  const db = useCatalog()
  const route = useRoute()
  const router = useRouter()
  const search = ref('')
  const order = ref('recent')
  const view = computed(() => String(route.query.view || 'all'))
  const project = computed(() => Number(route.query.project) || undefined)
  const folder = computed(() => Number(route.query.folder) || undefined)
  const tag = computed(() => Number(route.query.tag) || undefined)
  const deleted = computed(() => view.value === 'trash')
  function navigate(query: LocationQueryRaw = {}) {
    search.value = ''
    router.replace({ path: '/library', query })
  }
  function apply({ search: text, order: sort, ...query }: LibraryFilters) {
    navigate(query)
    search.value = text
    order.value = sort
  }
  const labels = computed(() => new Map(db.tags.map((t) => [t.id, t.name])))
  const filtered = computed(() => {
    const source = deleted.value ? db.trash : db.papers
    const terms = search.value.trim().toLowerCase().split(/\s+/)
    const folders = folder.value ? descendants(db.folders, folder.value) : undefined
    const result = source.filter((p) => {
      if (view.value === 'favorite' && !p.favorite) return false
      if (view.value === 'inbox' && p.folder_ids.length) return false
      if (['unread', 'reading', 'read'].includes(view.value) && p.status !== view.value)
        return false
      if (project.value && !p.project_ids.includes(project.value)) return false
      if (folders && !p.folder_ids.some((id) => folders.has(id))) return false
      if (tag.value && !p.tag_ids.includes(tag.value)) return false
      if (!terms[0]) return true
      const text = [
        p.title,
        ...p.authors,
        p.year,
        p.journal,
        p.doi,
        p.arxiv_id,
        p.abstract,
        p.notes,
        p.filename,
        ...p.tag_ids.map((id) => labels.value.get(id)),
      ]
        .join(' ')
        .toLowerCase()
      return terms.every((term) => text.includes(term))
    })
    if (order.value === 'year') result.sort((a, b) => (b.year || 0) - (a.year || 0))
    if (order.value === 'title') result.sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'))
    return result
  })
  return { search, order, view, project, folder, tag, deleted, navigate, apply, filtered }
}
