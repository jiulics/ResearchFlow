import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { json, request, errorText } from '../../api/http'
import { send } from '../shared'
import { exportVersion } from './history'
import { useDraft } from './useDraft'
import { blank, collections, type Kind, type Draft } from './types'
export function useEditor(props: { kind: Kind }) {
  const route = useRoute()
  const router = useRouter()
  const report = props.kind === 'report',
    label = report ? '报告' : '笔记'
  const items = ref<Draft[]>([])
  const busy = ref(true)
  const list = ref<Awaited<ReturnType<typeof collections>>>([[], [], [], []])
  const search = ref(''),
    mode = ref('编辑'),
    status = ref(''),
    format = ref(report ? 'docx' : 'md')
  const matches = computed(() =>
    items.value.filter((x) =>
      (x.title + x.body).toLowerCase().includes(search.value.toLowerCase()),
    ),
  )
  const { draft, dirty, stale, latest, setDraft, resume } = useDraft(props.kind, items, status)
  const links = computed(() => [
    {
      field: 'papers' as const,
      label: '文献',
      options: list.value[0].map((p) => ({ id: p.id, name: p.title })),
    },
    { field: 'runs' as const, label: '实验', options: list.value[1] },
    { field: 'tags' as const, label: '标签', options: list.value[3] },
  ])
  function select(item = blank(props.kind), force = false) {
    if (!force && (busy.value || (dirty.value && !confirm('放弃本次修改？')))) return
    setDraft(item)
    if (route.query.id && Number(route.query.id) !== item.id) {
      router.replace({ query: { ...route.query, id: item.id } })
    }
    status.value = ''
    mode.value = '编辑'
  }
  async function load() {
    items.value = await json('/documents?kind=' + props.kind)
  }
  async function refresh() {
    try {
      await load()
    } catch (e) {
      status.value = errorText(e)
    }
  }
  async function refreshConflict(id: number) {
    try {
      // Fetch this draft first so a library merge becomes a visible revision.
      const current = await json<Draft>('/documents/' + id)
      if (current.kind === props.kind) {
        items.value = items.value.map((item) => (item.id === id ? current : item))
        if (stale.value) list.value = await collections()
        return
      }
    } catch {
      // A document removed in another window is absent from the refreshed list.
    }
    await refresh()
  }
  onMounted(async () => {
    try {
      await load()
      resume(Number(route.query.id))
      list.value = await collections()
    } catch (e) {
      status.value = errorText(e)
    } finally {
      busy.value = false
    }
  })
  watch(
    () => route.query.id,
    (id) => {
      if (id && Number(id) !== draft.value.id) select(items.value.find((d) => d.id === Number(id)))
    },
  )
  async function save(exporting = false, copy = false) {
    if (busy.value) return
    if (!draft.value.title.trim()) {
      status.value = '请输入标题'
      return
    }
    const data = copy ? duplicate(draft.value) : draft.value
    const id = data.id
    busy.value = true
    try {
      const result = await send<Draft & { id: number; version: number }>(
        id ? '/documents/' + id : '/documents',
        data,
        id ? 'PUT' : 'POST',
      )
      select(result, true)
      status.value = copy ? '当前修改已另存为副本' : '已保存'
      await refresh()
      if (exporting) await exportVersion(result.id, result.version, result.title, format.value)
    } catch (e) {
      status.value = errorText(e)
      if (id) await refreshConflict(id)
    } finally {
      busy.value = false
    }
  }
  function restored(item: Draft) {
    select(item, true)
    status.value = '已恢复为新版本 v' + item.version
    refresh()
  }
  async function remove() {
    if (busy.value || !confirm('删除《' + draft.value.title + '》和全部历史版本？')) return
    busy.value = true
    try {
      await request('/documents/' + draft.value.id + '?expected_version=' + draft.value.version, {
        method: 'DELETE',
      })
      await load()
      select(items.value[0], true)
    } catch (e) {
      status.value = errorText(e)
      if (draft.value.id) await refreshConflict(draft.value.id)
    } finally {
      busy.value = false
    }
  }
  function references() {
    const entries = list.value[0].filter((p) => draft.value.papers.includes(p.id))
    const lines = entries.map(
      (p, i) =>
        '[' +
        (i + 1) +
        '] ' +
        [p.authors.join(', '), p.title, p.journal, p.year, p.doi || p.arxiv_id || p.url]
          .filter(Boolean)
          .join('. '),
    )
    if (lines.length) draft.value.body += '\n\n## 参考文献\n\n' + lines.join('\n\n')
  }
  return {
    report,
    label,
    busy,
    dirty,
    stale,
    latest,
    refresh,
    restored,
    draft,
    list,
    search,
    mode,
    status,
    format,
    matches,
    links,
    select,
    save,
    remove,
    references,
  }
}

function duplicate(draft: Draft): Draft {
  const { id, version, ...data } = draft
  return { ...data, title: data.title.slice(0, 495) + '（副本）' }
}
