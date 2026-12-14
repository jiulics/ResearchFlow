import { onScopeDispose, watch, type Ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { Draft } from './types'

export function useDocumentLocation(
  draft: Ref<Draft>,
  busy: Ref<boolean>,
  open: (id: number) => Promise<void>,
) {
  const route = useRoute()
  const router = useRouter()
  const page = route.name
  let disposed = false
  let pending: number | undefined
  const active = () => !disposed && route.name === page
  const requested = () => Number(route.query.id) || 0
  const wanted = (id: number) => active() && (pending === undefined || pending === id)
  onScopeDispose(() => {
    disposed = true
  })

  function navigate(id: number) {
    if (id > 0 && id !== draft.value.id) void open(id)
  }

  // Back, forward and search can change the hash while a disabled editor is saving.
  watch(requested, (id) => {
    if (!active() || !Number.isSafeInteger(id) || id < 0) return
    if (busy.value) pending = id
    else navigate(id)
  })

  function updateLocation(id?: number) {
    if (!active() || pending !== undefined || !route.query.id || requested() === id) return
    void router.replace({ query: { ...route.query, id } })
  }

  function finish() {
    busy.value = false
    const id = pending
    pending = undefined
    if (active() && id) navigate(id)
  }

  return { requested, active, wanted, updateLocation, finish }
}
