import { inject, provide, shallowReactive, watch, type ComputedRef, type InjectionKey } from 'vue'
import { libraryApi } from '../../api/library'
import { api } from '../../api/runs'
import { errorText } from '../../api/http'
import { send } from '../../features/shared'
import type { Run } from '../../types/experiment'
import type { Folder, LibraryFilters, Paper, Project, Tag } from '../../types/library'

export type PaperRow = Pick<
  Paper,
  | 'id'
  | 'title'
  | 'authors'
  | 'year'
  | 'journal'
  | 'doi'
  | 'arxiv_id'
  | 'pdf_urls'
  | 'favorite'
  | 'status'
  | 'page'
  | 'page_count'
  | 'version_id'
  | 'merged_from'
  | 'merged_into'
  | 'deleted_at'
  | 'tag_ids'
>

function emptyPage() {
  return {
    total: 0,
    page: 1,
    page_size: 50,
    items: [] as PaperRow[],
    stats: { all: 0, trash: 0, favorite: 0, inbox: 0 },
  }
}

function query(filters: LibraryFilters) {
  const trash = filters.view === 'trash'
  return { filters: trash ? { ...filters, view: 'all' } : filters, trash }
}

export function previewCount(filters: LibraryFilters) {
  return send<{ total: number }>('/papers/search/count', query(filters))
}

function createLibrary(filters: ComputedRef<LibraryFilters>) {
  let metadataRequest = 0
  let pageRequest = 0
  const state = shallowReactive({
    projects: [] as Project[],
    folders: [] as Folder[],
    tags: [] as Tag[],
    runs: [] as Run[],
    results: emptyPage(),
    loading: true,
    searching: true,
    selectionKey: 0,
    metadataError: '',
    queryError: '',
    get error() {
      return this.metadataError || this.queryError
    },
    reload,
    goTo,
    selectAll,
  })

  async function refreshMetadata() {
    const ticket = ++metadataRequest
    state.loading = true
    state.metadataError = ''
    try {
      const [projects, folders, tags, runs] = await Promise.all([
        libraryApi.projects(),
        libraryApi.folders(),
        libraryApi.tags(),
        api.list(),
      ])
      if (ticket === metadataRequest) Object.assign(state, { projects, folders, tags, runs })
    } catch (e) {
      if (ticket === metadataRequest) state.metadataError = errorText(e)
    } finally {
      if (ticket === metadataRequest) state.loading = false
    }
  }

  async function goTo(page: number) {
    const ticket = ++pageRequest
    state.searching = true
    state.queryError = ''
    try {
      const result = await send<ReturnType<typeof emptyPage>>('/papers/search', {
        ...query(filters.value),
        page,
      })
      if (ticket === pageRequest) state.results = result
    } catch (e) {
      if (ticket === pageRequest) {
        state.results = emptyPage()
        state.queryError = errorText(e)
      }
    } finally {
      if (ticket === pageRequest) state.searching = false
    }
  }

  async function reload() {
    state.selectionKey++
    await Promise.all([refreshMetadata(), goTo(state.results.page)])
  }

  async function selectAll() {
    const revision = state.selectionKey
    const { ids } = await send<{ ids: number[] }>('/papers/search/ids', { filters: filters.value })
    if (revision !== state.selectionKey) return
    if (ids.length !== state.results.total) {
      await reload()
      throw new Error('文献列表已更新，请重新勾选。')
    }
    return ids
  }

  watch(filters, (next, previous, onCleanup) => {
    // Invalidate immediately, including the short interval while typing.
    pageRequest++
    state.searching = true
    state.selectionKey++
    if (next.search === previous.search) {
      void goTo(1)
      return
    }
    const timer = window.setTimeout(() => goTo(1), 35)
    onCleanup(() => window.clearTimeout(timer))
  })
  return state
}

const key: InjectionKey<ReturnType<typeof createLibrary>> = Symbol('library')

export function provideLibrary(filters: ComputedRef<LibraryFilters>) {
  const db = createLibrary(filters)
  provide(key, db)
  return db
}

export function useLibrary() {
  return inject(key)!
}
