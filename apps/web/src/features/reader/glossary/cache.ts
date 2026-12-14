import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import { onBeforeUnmount } from 'vue'
import { tabStorage } from '../../../api/workspaceMode'
import type { Project } from '../../../types/library'
import type { TermForm } from './quickTerm'
import type { ImportPreview } from './terms'

export type Snapshot = { body: string; revision: string }
type LocalEdits = { draft?: Snapshot; preview?: ImportPreview }
export type Glossary = LocalEdits & {
  id: number
  key: string
  quick?: TermForm
  saved?: Snapshot
  pending: '' | 'load' | 'save'
  error: string
  message: string
  volatile: boolean
  blocked: boolean
  ticket: number
}

function restore(key: string): LocalEdits {
  try {
    const raw = tabStorage.getItem(key)
    if (raw) {
      const { draft, preview } = JSON.parse(raw)
      return {
        draft:
          typeof draft?.body === 'string' && typeof draft.revision === 'string' ? draft : undefined,
        preview: typeof preview?.text === 'string' ? preview : undefined,
      }
    }
  } catch {
    // The active reader still keeps edits when session storage is unavailable.
  }
  return {}
}

export function start(project: Project): Glossary {
  const key = 'rf.draft.glossary.' + project.id + '.' + project.created_at
  return {
    ...restore(key),
    key,
    id: project.id,
    pending: '',
    message: '',
    error: '',
    volatile: false,
    blocked: false,
    ticket: 0,
  }
}

export function persist(entry: Glossary) {
  const { key, draft, preview } = entry
  try {
    if (draft || preview) tabStorage.setItem(key, JSON.stringify({ draft, preview }))
    else tabStorage.removeItem(key)
    entry.volatile = false
  } catch {
    entry.volatile = true
  }
}

export function protect(entries: Map<number, Glossary>) {
  const atRisk = () =>
    [...entries.values()].some((item) => item.volatile && (item.draft || item.preview))
  function leave() {
    return !atRisk() || confirm('部分术语草稿只能暂存在当前阅读器。仍要离开吗？')
  }
  function unload(event: BeforeUnloadEvent) {
    if (atRisk()) event.preventDefault()
  }
  onBeforeRouteLeave(leave)
  onBeforeRouteUpdate(
    (to, from) => (to.path === from.path && to.query.version === from.query.version) || leave(),
  )
  window.addEventListener('beforeunload', unload)
  onBeforeUnmount(() => window.removeEventListener('beforeunload', unload))
}
