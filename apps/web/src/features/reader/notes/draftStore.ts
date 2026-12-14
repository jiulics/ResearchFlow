import { reactive, onBeforeUnmount } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import { tabStorage } from '../../../api/workspaceMode'
import type { Picked } from '../pdf'

export type NoteDraft = Picked & { text: string }
type Store = {
  drafts: Map<number, NoteDraft>
  pending: Set<number>
  errors: Map<number, string>
  volatile: boolean
  users: number
  saved?: { page: number; selection: Picked }
}

// A fast return to this reader must see an earlier request that is still saving.
const open = new Map<string, Store>()
function restore(key: string) {
  const drafts = new Map<number, NoteDraft>()
  try {
    const raw = tabStorage.getItem(key)
    if (raw) {
      const stored: [number, NoteDraft][] = JSON.parse(raw)
      for (const [n, draft] of stored) {
        if (
          Number.isInteger(n) &&
          typeof draft?.text === 'string' &&
          draft.text &&
          typeof draft.quote === 'string' &&
          Array.isArray(draft.rects)
        )
          drafts.set(n, draft)
      }
    }
  } catch {
    // Storage may be unavailable. Subsequent edits stay in this reader.
  }
  return drafts
}

export function useDraftStore(key: string) {
  const store: Store =
    open.get(key) ??
    reactive({
      drafts: restore(key),
      pending: new Set<number>(),
      errors: new Map<number, string>(),
      volatile: false,
      users: 0,
    })
  open.set(key, store)
  store.users++
  function persist() {
    try {
      if (store.drafts.size) tabStorage.setItem(key, JSON.stringify([...store.drafts]))
      else tabStorage.removeItem(key)
      store.volatile = false
    } catch {
      store.volatile = true
    }
  }
  function release() {
    if (!store.users && !store.pending.size) open.delete(key)
  }
  const atRisk = () => store.volatile && store.drafts.size > 0
  function canLeave() {
    return !atRisk() || confirm('批注草稿只能保存在当前阅读器，离开后将丢失。仍要离开吗？')
  }
  function beforeUnload(event: BeforeUnloadEvent) {
    if (atRisk()) event.preventDefault()
  }
  onBeforeRouteLeave(canLeave)
  onBeforeRouteUpdate(
    (to, from) => (to.path === from.path && to.query.version === from.query.version) || canLeave(),
  )
  window.addEventListener('beforeunload', beforeUnload)
  onBeforeUnmount(() => {
    window.removeEventListener('beforeunload', beforeUnload)
    store.users--
    release()
  })
  return { store, persist, release }
}
