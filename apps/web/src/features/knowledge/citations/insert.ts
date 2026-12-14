import { nextTick } from 'vue'
import type { Citation, Draft } from '../types'

export function insertCitation(
  draft: Draft,
  editor: HTMLTextAreaElement | undefined,
  source: Citation,
  quote: boolean,
) {
  const same = draft.evidence.findIndex(
    (item) => item.kind === source.kind && item.path === source.path && item.text === source.text,
  )
  const number = same === -1 ? draft.evidence.push(source) : same + 1
  const body = draft.body.replace(/\r\n?/g, '\n')
  const caret = editor?.selectionEnd ?? body.length
  const prefix = body.slice(0, caret)
  const suffix = body.slice(caret)
  const marker = '[' + number + ']'
  const inserted = quote
    ? (prefix ? '\n\n' : '') +
      '> ' +
      source.text.replace(/\n/g, '\n> ') +
      ' ' +
      marker +
      (suffix ? '\n\n' : '')
    : marker
  draft.body = prefix + inserted + suffix
  const next = prefix.length + inserted.length
  void nextTick(() => {
    editor?.focus()
    editor?.setSelectionRange(next, next)
  })
}
