import { computed, reactive, watch } from 'vue'
import type { PDFDocumentProxy } from 'pdfjs-dist'
import { errorText } from '../../../api/http'
import type { Paper } from '../../../types/library'
import { send } from '../../shared'
import type { Picked } from '../pdf'
import { useDraftStore } from './draftStore'

type Source = {
  paper: Paper
  version: number
  page: number
  doc: PDFDocumentProxy
  selection: string
  rects: number[][]
  color: string
}

export type SavedNote = { page: number; selection: Picked }
export type DraftEditor = ReturnType<typeof useNoteDrafts>

export function useNoteDrafts(source: Source, updated: (saved: SavedNote) => void) {
  const { paper, version, doc } = source
  const fingerprint =
    paper.versions.find((item) => item.id === version)?.sha256 || doc.fingerprints[0]
  const key = 'rf.draft.annotation.' + [paper.id, version, fingerprint].join('.')
  const { store, persist, release } = useDraftStore(key)
  const draft = computed(() => store.drafts.get(source.page))
  const picked = computed(() => ({ quote: source.selection, rects: source.rects }))
  const pending = computed(() => store.pending.has(source.page))
  const others = computed(() =>
    [...store.drafts.keys()].filter((n) => n !== source.page).sort((a, b) => a - b),
  )
  watch(
    () => store.saved,
    (saved) => {
      if (saved) updated(saved)
    },
  )

  function edit(text: string, selection: Picked = draft.value ?? picked.value) {
    if (pending.value) return
    store.errors.delete(source.page)
    if (text)
      store.drafts.set(source.page, { text, quote: selection.quote, rects: selection.rects })
    else store.drafts.delete(source.page)
    persist()
  }
  async function save() {
    const { page, color } = source
    const item = draft.value
    if (!item?.text.trim() || pending.value) return
    store.pending.add(page)
    store.errors.delete(page)
    try {
      await send('/papers/' + paper.id + '/annotations', {
        ...item,
        page,
        color,
        version_id: version,
        kind: 'note',
      })
      store.drafts.delete(page)
      persist()
      store.saved = { page, selection: { quote: item.quote, rects: item.rects } }
    } catch (error) {
      store.errors.set(page, errorText(error))
    } finally {
      store.pending.delete(page)
      release()
    }
  }

  return reactive({
    text: computed(() => draft.value?.text ?? ''),
    quote: computed(() => draft.value?.quote ?? source.selection),
    changed: computed(
      () =>
        !!draft.value &&
        !!source.selection &&
        (source.selection !== draft.value.quote ||
          JSON.stringify(source.rects) !== JSON.stringify(draft.value.rects)),
    ),
    pending,
    others,
    error: computed(() => store.errors.get(source.page)),
    volatile: computed(() => store.volatile),
    edit,
    save,
    replace: () => edit(draft.value!.text, picked.value),
    detach: () => edit(draft.value!.text, { quote: '', rects: [] }),
  })
}
