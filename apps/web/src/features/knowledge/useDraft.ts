import { tabStorage } from '../../api/workspaceMode'
import { computed, ref, watch, type Ref } from 'vue'
import { blank, type Draft, type Kind } from './types'

type CachedDraft = { id?: number; unsaved?: Draft }

function readCache(key: string): CachedDraft | undefined {
  try {
    const raw = tabStorage.getItem(key)
    if (!raw) return
    const data = JSON.parse(raw) as CachedDraft | Draft
    if ('kind' in data) return { id: data.id, unsaved: data }
    return data
  } catch {
    return
  }
}

// A saved receipt may arrive after navigation. Compare content, ignoring timestamps
// and the ordering of fields in citation objects returned by the database.
function editable(draft: Draft) {
  const evidence = draft.evidence.map((source) =>
    Object.entries(source).sort(([a], [b]) => a.localeCompare(b)),
  )
  return JSON.stringify([
    draft.id,
    draft.kind,
    draft.title,
    draft.body,
    draft.project_id,
    draft.papers,
    draft.runs,
    draft.tags,
    evidence,
  ])
}

export function useDraft(kind: Kind, status: Ref<string>) {
  const key = 'rf.draft.' + kind
  const cache = readCache(key)
  const entry = (id?: number) => key + '.' + (id ?? 'new')
  const draft = ref(blank(kind))
  const latest = ref<Draft>()
  const baseline = ref('')
  const dirty = computed(() => !!baseline.value && JSON.stringify(draft.value) !== baseline.value)
  const stale = computed(() => !!draft.value.id && latest.value?.version !== draft.value.version)

  function persist(id: number | undefined, value?: Draft) {
    try {
      if (value) tabStorage.setItem(entry(id), JSON.stringify(value))
      else tabStorage.removeItem(entry(id))
      return true
    } catch {
      status.value = '本页无法暂存草稿，请及时保存。'
      return false
    }
  }

  function acknowledged(submitted: Draft) {
    const cached = readCache(entry(submitted.id))?.unsaved
    if (cached && JSON.stringify(cached) === JSON.stringify(submitted)) persist(submitted.id)
  }

  function recoverable(
    pending: Draft | undefined,
    item: Draft | null,
    id?: number,
  ): pending is Draft {
    if (!pending || pending.kind !== kind || pending.id !== id) return false
    return !item || editable(pending) !== editable(item)
  }

  // Earlier sessions cached one full draft at the cursor key. Preserve it before a deep link.
  const migrated = !cache?.unsaved || persist(cache.id, cache.unsaved)

  function setDraft(item: Draft, recover = false) {
    if (dirty.value) persist(draft.value.id)
    latest.value = item.id ? item : undefined
    baseline.value = JSON.stringify(item)
    const pending = recover ? readCache(entry(item.id))?.unsaved : undefined
    draft.value = recoverable(pending, item, item.id) ? pending : JSON.parse(baseline.value)
  }

  function resume(item: Draft | null, requestedId: number) {
    const pending = readCache(entry(requestedId || cache?.id))?.unsaved ?? cache?.unsaved
    if (recoverable(pending, item, requestedId || cache?.id)) {
      setDraft(item && pending.id === item.id ? item : blank(kind))
      if (pending.id && !pending.version) pending.version = 1
      draft.value = pending
      return
    }
    setDraft(item || blank(kind))
    if (!item && requestedId) status.value = '未找到此文档，请核对来源。'
  }

  watch(
    draft,
    (value) => {
      if (!baseline.value) return
      try {
        if (persist(value.id, dirty.value ? value : undefined) && migrated)
          tabStorage.setItem(key, JSON.stringify({ id: value.id }))
      } catch {
        if (dirty.value) status.value = '本页无法暂存草稿，请及时保存。'
      }
    },
    { deep: true },
  )
  return { draft, dirty, stale, latest, setDraft, resume, acknowledged, cachedId: cache?.id }
}
