import { computed, onBeforeUnmount, reactive, shallowReactive, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import type { PDFDocumentProxy } from 'pdfjs-dist'
import { errorText, json } from '../../../api/http'
import { tabStorage } from '../../../api/workspaceMode'
import { correctionCache, type Correction } from '../correctionCache'

export type TextSource = { visible: boolean; base: string; page: number; doc: PDFDocumentProxy }
export type SavedPage = { body: string; revision: string; ocr: 0 | 1 }
export type TextPage = {
  number: number
  path: string
  key: string
  saved?: SavedPage
  undo?: SavedPage
  draft?: Correction
  editing: boolean
  volatile: boolean
  pending: 'load' | 'scan' | 'save' | ''
  status: string
  failure: string
}

export function hasConflict(item: TextPage) {
  return !!item.saved && !!item.draft && item.draft.revision !== item.saved.revision
}

export function usePageText(props: TextSource) {
  const cache = correctionCache()
  const fingerprint = props.doc.fingerprints[0] || props.base
  const prefix = 'rf.draft.source.' + [props.base, fingerprint].join('.') + '.'
  const key = (page: number) => prefix + page
  const pages = shallowReactive(new Map<number, TextPage>())
  const reading = new WeakMap<TextPage, AbortController>()
  const page = computed(() => pages.get(props.page))
  const otherDrafts = computed(() =>
    [...pages.values()].filter((item) => item.number !== props.page && item.draft),
  )

  function get(number: number) {
    const existing = pages.get(number)
    if (existing) return existing
    const draft = cache.read(key(number)) ?? undefined
    const item = reactive<TextPage>({
      number,
      key: key(number),
      path: props.base + '/pages/' + number,
      pending: '',
      draft,
      editing: !!draft,
      volatile: false,
      status: draft ? '已恢复本页草稿' : '',
      failure: '',
    })
    pages.set(number, item)
    return item
  }

  // Store only page numbers in this index. A long PDF never needs a scan of every page key.
  const index = prefix + 'pages'
  function draftPages() {
    try {
      return (tabStorage.getItem(index) || '').split(',').map(Number)
    } catch {
      return []
    }
  }
  for (const number of draftPages()) {
    if (Number.isInteger(number) && number >= 1 && number <= props.doc.numPages) get(number)
  }
  watch(
    () =>
      [...pages.values()]
        .filter((item) => item.draft)
        .map((item) => item.number)
        .join(','),
    (numbers) => {
      try {
        if (numbers) tabStorage.setItem(index, numbers)
        else tabStorage.removeItem(index)
      } catch {
        // The in-memory page list still links to drafts when storage is full.
      }
    },
    { flush: 'sync' },
  )

  function blocked(number: number) {
    const item = pages.get(number)
    return item
      ? item.editing || item.pending === 'scan' || item.pending === 'save'
      : !!cache.read(key(number))
  }

  function clear(item: TextPage) {
    if (item.draft) cache.clearSubmitted(item.key, item.draft.revision, item.draft.text)
    item.draft = undefined
    item.volatile = false
    item.editing = false
    item.failure = ''
    item.status = ''
  }

  function edit(item: TextPage, text: string) {
    if (!item.saved) return
    const draft =
      text !== item.saved.body ? { text, fingerprint, revision: item.saved.revision } : undefined
    item.draft = draft
    item.editing = true
    item.volatile = !cache.write(item.key, draft ?? null)
    item.status = draft && !item.volatile ? '草稿已暂存至本窗口，关闭前请保存。' : ''
    item.failure = ''
  }

  async function load(item: TextPage) {
    if (item.pending && item.pending !== 'load') return
    reading.get(item)?.abort()
    const controller = new AbortController()
    reading.set(item, controller)
    const { signal } = controller
    item.pending = 'load'
    item.failure = ''
    try {
      const latest = await json<SavedPage>(item.path + '?editing=true', { signal })
      if (signal.aborted) return
      if (item.saved && latest.revision !== item.saved.revision) {
        item.undo = undefined
        item.status = '已载入最新文字'
      }
      item.saved = latest
      if (item.draft?.text === latest.body) clear(item)
    } catch (error) {
      if (!signal.aborted) item.failure = errorText(error)
    } finally {
      if (!signal.aborted) {
        reading.delete(item)
        item.pending = ''
      }
    }
  }

  watch(
    [() => props.visible, () => props.page],
    ([visible, number], _, cleanup) => {
      if (!visible) return
      const item = get(number)
      void load(item)
      cleanup(() => {
        if (!item.draft && !item.undo && (!item.pending || item.pending === 'load')) {
          reading.get(item)?.abort()
          pages.delete(number)
        }
      })
    },
    { immediate: true },
  )

  function unprotected() {
    return [...pages.values()].some((item) => item.volatile && item.draft)
  }
  function canLeave() {
    return !unprotected() || confirm('部分文字草稿只能保存在当前阅读器。离开后将丢失，仍要离开吗？')
  }
  function beforeUnload(event: BeforeUnloadEvent) {
    if (unprotected()) event.preventDefault()
  }
  onBeforeRouteLeave(canLeave)
  onBeforeRouteUpdate(
    (to, from) => (to.path === from.path && to.query.version === from.query.version) || canLeave(),
  )
  window.addEventListener('beforeunload', beforeUnload)
  onBeforeUnmount(() => {
    window.removeEventListener('beforeunload', beforeUnload)
    for (const item of pages.values()) reading.get(item)?.abort()
  })

  return { page, pages, otherDrafts, blocked, load, edit, clear }
}
