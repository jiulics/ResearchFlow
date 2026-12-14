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

  function params() {
    const query = new URLSearchParams()
    if (filters.q.trim()) query.set('q', filters.q.trim())
    if (filters.kind) query.set('kind', filters.kind)
    if (filters.project) query.set('project_id', String(filters.project))
    if (filters.tag === -1) query.set('untagged', 'true')
    if (filters.tag > 0) query.set('tag_id', String(filters.tag))
    if (filters.order !== 'recent') query.set('order', filters.order)
    return query
  }

  async function load(page: number) {
    const token = ++request
    error.value = ''
    busy.value = true
    const query = params()
    try {
      if (page > 1) query.set('page', String(page))
      const data = await json<Archive>('/annotations?' + query)
      if (token !== request || route.name !== 'annotations') return
      results.value = data
      if (data.page > 1) query.set('page', String(data.page))
      else query.delete('page')
      await router.replace({ path: '/annotations', query: Object.fromEntries(query) })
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
      await load(Number(route.query.page) || 1)
    } catch (e) {
      error.value = errorText(e)
    }
  })

  return { filters, tags, projects, selected, results, busy, error, load, search, reset }
}
