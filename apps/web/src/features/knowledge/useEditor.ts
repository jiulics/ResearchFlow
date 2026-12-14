import { computed, onMounted, ref } from 'vue'
import { useDocumentLocation } from './useDocumentLocation'
import { json, request, errorText } from '../../api/http'
import { send } from '../shared'
import { exportVersion } from './history'
import { useCatalog } from './useCatalog'
import { useDraft } from './useDraft'
import { blank, collections, emptyCollections, type Kind, type Draft } from './types'

export function useEditor(props: { kind: Kind }) {
  const report = props.kind === 'report'
  const label = report ? '报告' : '笔记'
  const busy = ref(true)
  const list = ref(emptyCollections())
  const mode = ref('编辑')
  const status = ref('')
  const receipt = ref('')
  const format = ref(report ? 'docx' : 'md')
  const { catalog, load } = useCatalog(props.kind)
  const { draft, dirty, stale, latest, setDraft, resume, acknowledged, cachedId } = useDraft(
    props.kind,
    status,
  )
  const feedback = computed(
    () => status.value || (dirty.value ? '当前修改尚未保存' : receipt.value),
  )
  const links = computed(() => [
    { field: 'runs' as const, label: '实验', options: list.value.runs },
    { field: 'tags' as const, label: '标签', options: list.value.tags },
  ])
  const canChange = () => !busy.value && (!dirty.value || confirm('放弃本次修改？'))

  const { requested, active, wanted, updateLocation, finish } = useDocumentLocation(
    draft,
    busy,
    open,
  )

  function select(item = blank(props.kind), force = false, recover = false) {
    if (!active() || (!force && !canChange())) return
    setDraft(item, recover)
    updateLocation(item.id)
    status.value = ''
    receipt.value = ''
    mode.value = '编辑'
  }

  async function open(id: number) {
    if (!canChange()) return updateLocation(draft.value.id)
    busy.value = true
    try {
      const selected = await json<Draft>('/documents/' + id)
      if (!wanted(id)) return
      if (selected.kind !== props.kind) throw new Error('此链接对应另一种文档。')
      select(selected, true, true)
    } catch (e) {
      status.value = errorText(e)
      updateLocation(draft.value.id)
    } finally {
      finish()
    }
  }

  async function refresh() {
    const id = draft.value.id
    if (!active()) return
    const current = await load(catalog.value.data?.page, id)
    if (id && draft.value.id === id && current !== undefined) {
      latest.value = current ?? undefined
      if (stale.value) list.value = await collections()
    }
  }

  onMounted(async () => {
    try {
      const id = requested()
      const [current, options] = await Promise.all([load(1, id || cachedId || 0), collections()])
      if (!active()) return
      list.value = options
      if (current !== undefined) resume(current, id)
    } catch (e) {
      status.value = errorText(e)
    } finally {
      finish()
    }
  })

  async function save(exporting = false, copy = false) {
    if (busy.value) return
    if (!draft.value.title.trim()) {
      status.value = '请输入标题'
      return
    }
    const submitted = draft.value
    const data = copy ? duplicate(submitted) : submitted
    const id = data.id
    busy.value = true
    try {
      const result = await send<Draft & { id: number; version: number }>(
        id ? '/documents/' + id : '/documents',
        data,
        id ? 'PUT' : 'POST',
      )
      if (active()) select(result, true)
      else acknowledged(submitted)
      receipt.value = copy ? '当前修改已另存为副本' : '已保存'
      if (active()) await load()
      if (exporting) await exportVersion(result.id, result.version, result.title, format.value)
    } catch (e) {
      status.value = errorText(e)
      if (id) await refresh()
    } finally {
      finish()
    }
  }

  function restored(item: Draft) {
    if (!active() || busy.value || dirty.value || item.id !== draft.value.id) return
    select(item, true)
    receipt.value = '已恢复为新版本 v' + item.version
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
      finish()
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
      finish()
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
    status: feedback,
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
