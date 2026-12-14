import { ref, watch, onScopeDispose } from 'vue'
import { errorText, json } from '../../api/http'
import type { Page } from '../projects/models'
import type { Draft, Kind } from './types'

type Entry = { id: number; title: string; version: number; preview: string }
type Result = Page<Entry> & { active?: Draft | null }
export type Catalog = {
  project: number | null
  tag: number | null
  query: string
  data?: Result
  loading: boolean
  error: string
}

export function useCatalog(kind: Kind) {
  const catalog = ref<Catalog>({ project: null, tag: null, query: '', loading: false, error: '' })
  let signal: AbortController | undefined
  let timer = 0

  async function load(page = 1, focus?: number) {
    window.clearTimeout(timer)
    signal?.abort()
    const current = new AbortController()
    signal = current
    const state = catalog.value
    state.loading = true
    state.error = ''
    const parameters = new URLSearchParams({ kind, page: String(page), q: state.query.trim() })
    if (focus !== undefined) parameters.set('focus', String(focus))
    if (state.project) parameters.set('project_id', String(state.project))
    if (state.tag) parameters.set('tag_id', String(state.tag))
    try {
      const result = await json<Result>('/documents/catalog?' + parameters, {
        signal: current.signal,
      })
      if (current.signal.aborted) return
      const { active, ...index } = result
      state.data = index
      return active
    } catch (e) {
      if (current.signal.aborted) return
      state.error = errorText(e)
    } finally {
      if (!current.signal.aborted) state.loading = false
    }
  }

  watch(
    () => [catalog.value.query, catalog.value.project, catalog.value.tag],
    () => {
      window.clearTimeout(timer)
      signal?.abort()
      catalog.value.loading = true
      timer = window.setTimeout(() => void load(), 130)
    },
    { flush: 'sync' },
  )
  onScopeDispose(() => {
    window.clearTimeout(timer)
    signal?.abort()
  })
  return { catalog, load }
}
