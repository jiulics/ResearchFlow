import { tabStorage } from '../../api/workspaceMode'

export type TranslationRow = {
  page: number
  translated: string
  original: string
  language: string
  fingerprint: string
  context_id: string
  revision: string
  source_changed: boolean
}

export type Correction = Pick<TranslationRow, 'revision' | 'fingerprint'> & { text: string }

// The backup dialog clears rf.draft.* on restore. Example tabs have their own prefix.
export function draftKey(row: TranslationRow) {
  return 'rf.draft.translation.' + [row.context_id, row.page, row.language].join('.')
}

export function correctionCache() {
  // Retain the active reader's edits when the browser's tab storage is full.
  const memory = new Map<string, Correction | null>()
  function read(key: string) {
    if (memory.has(key)) return memory.get(key)
    try {
      const raw = tabStorage.getItem(key)
      if (!raw) return
      const entry: Correction = JSON.parse(raw)
      if (typeof entry.text === 'string' && typeof entry.revision === 'string') return entry
    } catch {
      return
    }
  }
  function write(key: string, entry: Correction | null) {
    try {
      if (entry) tabStorage.setItem(key, JSON.stringify(entry))
      else tabStorage.removeItem(key)
      memory.delete(key)
      return true
    } catch {
      memory.set(key, entry)
      return false
    }
  }
  function clearSubmitted(key: string, revision: string, text: string) {
    const pending = read(key)
    if (pending?.revision === revision && pending.text === text) write(key, null)
  }
  return { read, write, clearSubmitted, inMemory: (key: string) => memory.has(key) }
}
