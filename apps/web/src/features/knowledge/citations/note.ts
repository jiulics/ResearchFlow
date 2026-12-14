import type { NoteSelection } from '../types'
import type { LocationQuery } from 'vue-router'
export type NoteText = { id: number; version: number; sha256: string; title: string; body: string }
export const notePath = (id: number, version: number) =>
  '/documents/sources/notes/' + id + '/' + version

export function fromLink(query: LocationQuery): NoteSelection {
  return {
    id: Number(query.source),
    version: Number(query.version),
    start: Number(query.start),
    end: Number(query.end),
    sha256: String(query.sha256 || ''),
  }
}

export function locate(note: NoteText, selection: NoteSelection) {
  const { start, end, sha256 } = selection
  if (
    note.sha256 !== sha256 ||
    !Number.isInteger(start) ||
    !Number.isInteger(end) ||
    start < 0 ||
    end <= start ||
    end - start > 4000
  )
    return
  const chars = Array.from(note.body)
  if (end > chars.length) return
  return {
    before: chars.slice(0, start).join(''),
    selected: chars.slice(start, end).join(''),
    after: chars.slice(end).join(''),
  }
}
