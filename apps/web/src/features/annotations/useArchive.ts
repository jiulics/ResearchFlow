import { onBeforeUnmount, onMounted, reactive, ref, shallowRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorText, json } from '../../api/http'
import { libraryApi } from '../../api/library'
import type { Project, Tag } from '../../types/library'
import type { Archive } from './records'

export function useArchive() {
  const route = useRoute()
  const router = useRouter()
  const filters = reactive({
    q: String(route.query.q || ''),
    kind: String(route.query.kind || ''),
    tag: route.query.untagged ? -1 : Number(route.query.tag_id) || 0,
    project: Number(route.query.project_id) || 0,
    order: String(route.query.order || 'recent'),
  })
  const tags = ref<Tag[]>([])
  const projects = ref<Project[]>([])
  const selected = ref(new Set<number>())
  const results = shallowRef<Archive>({
    items: [],
    total: 0,
    page: 1,
    paper_count: 0,
    page_size: 30,
  })
  const error = ref('')
  const busy = ref(false)
  let request = 0

  function params(page: number) {
    const query = new URLSearchParams()
    if (filters.q.trim()) query.set('q', filters.q.trim())
    if (filters.kind) query.set('kind', filters.kind)
    if (filters.project) query.set('project_id', String(filters.project))
    if (filters.tag === -1) query.set('untagged', 'true')
    if (filters.tag > 0) query.set('tag_id', String(filters.tag))
    if (filters.order !== 'recent') query.set('order', filters.order)
    if (page > 1) query.set('page', String(page))
    return query
  }

  let applied = params(Number(route.query.page) || 1)

  // Only a user action changes the URL. A late response must not cancel opening the reader.
  function load(page: number) {
    applied = params(page)
    void router.replace({ path: '/annotations', query: Object.fromEntries(applied) })
    return reload()
  }

  async function reload() {
    const token = ++request
    error.value = ''
    busy.value = true
    try {
      const data = await json<Archive>('/annotations?' + applied)
      if (token !== request || route.name !== 'annotations') return
      results.value = data
    } catch (e) {
      if (token === request) error.value = errorText(e)
    } finally {
      if (token === request) busy.value = false
    }
  }

  function search() {
    selected.value.clear()
    return load(1)
  }

  function reset() {
    Object.assign(filters, { q: '', kind: '', tag: 0, project: 0, order: 'recent' })
    search()
  }

  onBeforeUnmount(() => {
    request++
  })

  onMounted(async () => {
    try {
      const [labels, groups] = await Promise.all([libraryApi.tags(), libraryApi.projects()])
      tags.value = labels
      projects.value = groups
      await reload()
    } catch (e) {
      error.value = errorText(e)
    }
  })

  return { filters, tags, projects, selected, results, busy, error, load, reload, search, reset }
}
