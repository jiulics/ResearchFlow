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

export function useDraft(kind: Kind, items: Ref<Draft[]>, status: Ref<string>) {
  const key = 'rf.draft.' + kind
  const draft = ref(blank(kind))
  const baseline = ref('')
  const latest = computed(() => items.value.find((item) => item.id === draft.value.id))
  const dirty = computed(() => !!baseline.value && JSON.stringify(draft.value) !== baseline.value)
  const stale = computed(() => !!draft.value.id && latest.value?.version !== draft.value.version)

  function setDraft(item: Draft) {
    baseline.value = JSON.stringify(item)
    draft.value = JSON.parse(baseline.value)
  }

  function resume(requestedId: number) {
    const cached = readCache(key)
    const requested = items.value.find((item) => item.id === requestedId)
    const previous = items.value.find((item) => item.id === cached?.id)
    const current = requested || previous || items.value[0]
    const resume = cached?.unsaved
    if (resume && resume.kind === kind && (!requested || requested.id === resume.id)) {
      setDraft(previous || blank(kind))
      if (resume.id && !resume.version) resume.version = 1
      draft.value = resume
      return
    }
    setDraft(current || blank(kind))
  }

  watch(
    draft,
    (value) => {
      if (!baseline.value) return
      try {
        const cache = { id: value.id, unsaved: dirty.value ? value : undefined }
        tabStorage.setItem(key, JSON.stringify(cache))
      } catch {
        if (dirty.value) status.value = '本页无法暂存草稿，请及时保存。'
      }
    },
    { deep: true },
  )

  return { draft, dirty, stale, latest, setDraft, resume }
}
