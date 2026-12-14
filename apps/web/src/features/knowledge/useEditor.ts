import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { json, request, errorText } from '../../api/http'
import { send } from '../shared'
import { exportVersion } from './history'
import { useCatalog } from './useCatalog'
import { useDraft } from './useDraft'
import { blank, collections, emptyCollections, type Kind, type Draft } from './types'

export function useEditor(props: { kind: Kind }) {
  const route = useRoute()
  const router = useRouter()
  const report = props.kind === 'report'
  const label = report ? '报告' : '笔记'
  const busy = ref(true)
  const list = ref(emptyCollections())
  const mode = ref('编辑')
  const status = ref('')
  const format = ref(report ? 'docx' : 'md')
  const { catalog, load } = useCatalog(props.kind)
  const { draft, dirty, stale, latest, setDraft, resume, cachedId } = useDraft(props.kind, status)
  const links = computed(() => [
    { field: 'runs' as const, label: '实验', options: list.value.runs },
    { field: 'tags' as const, label: '标签', options: list.value.tags },
  ])
  const canChange = () => !busy.value && (!dirty.value || confirm('放弃本次修改？'))

  function updateLocation(id?: number) {
    if (route.query.id && Number(route.query.id) !== id)
      void router.replace({ query: { ...route.query, id } })
  }

  function select(item = blank(props.kind), force = false, recover = false) {
    if (!force && !canChange()) return
    setDraft(item, recover)
    updateLocation(item.id)
    status.value = ''
    mode.value = '编辑'
  }

  async function open(id: number) {
    if (!canChange()) return updateLocation(draft.value.id)
    busy.value = true
    try {
      const selected = await json<Draft>('/documents/' + id)
      if (selected.kind !== props.kind) throw new Error('此链接对应另一种文档。')
      select(selected, true, true)
    } catch (e) {
      status.value = errorText(e)
      updateLocation(draft.value.id)
    } finally {
      busy.value = false
    }
  }

  async function refresh() {
    const id = draft.value.id
    const current = await load(catalog.value.data?.page, id)
    if (id && draft.value.id === id && current !== undefined) {
      latest.value = current ?? undefined
      if (stale.value) list.value = await collections()
    }
  }

  onMounted(async () => {
    try {
      const id = Number(route.query.id) || 0
      const [current, options] = await Promise.all([load(1, id || cachedId || 0), collections()])
      list.value = options
      if (current !== undefined) resume(current, id)
    } catch (e) {
      status.value = errorText(e)
    } finally {
      busy.value = false
    }
  })
  watch(
    () => route.query.id,
    (id) => {
      if (id && Number(id) !== draft.value.id) void open(Number(id))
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
      await load()
      if (exporting) await exportVersion(result.id, result.version, result.title, format.value)
    } catch (e) {
      status.value = errorText(e)
      if (id) await refresh()
    } finally {
      busy.value = false
    }
  }

  function restored(item: Draft) {
    select(item, true)
    status.value = '已恢复为新版本 v' + item.version
    void load()
  }

  async function remove() {
    if (busy.value || !confirm('删除《' + draft.value.title + '》和全部历史版本？')) return
    busy.value = true
    try {
      await request('/documents/' + draft.value.id + '?expected_version=' + draft.value.version, {
        method: 'DELETE',
      })
      select((await load(catalog.value.data?.page, 0)) || blank(props.kind), true)
    } catch (e) {
      status.value = errorText(e)
      if (draft.value.id) await refresh()
    } finally {
      busy.value = false
    }
  }

  async function references() {
    if (busy.value) return
    busy.value = true
    try {
      const entries = await send<string[]>('/documents/references', { ids: draft.value.papers })
      const lines = entries.map((entry, i) => '[' + (i + 1) + '] ' + entry)
      draft.value.body += '\n\n## 参考文献\n\n' + lines.join('\n\n')
    } catch (e) {
      status.value = errorText(e)
    } finally {
      busy.value = false
    }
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
    mode,
    status,
    format,
    catalog,
    load,
    open,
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
