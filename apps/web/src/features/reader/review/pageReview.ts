import { ref, computed, shallowRef, watch } from 'vue'
import type { TranslationRow } from '../correctionCache'
import { pageDifferences } from './pageDifferences'

export type Rejection = { page: number; reason: string; scan?: boolean }
export type ReviewProps = {
  rows: TranslationRow[]
  pages: number
  page: number
  visible: boolean
  rejected: Rejection[]
  disabled: boolean
}

type State = 'missing' | 'changed' | 'differences' | 'matched'
type Entry = { page: number; state: State; hint: string }
type Memo = { revision: string; entry: Entry }

export const states = {
  missing: '未译',
  changed: '原文更新',
  differences: '标记差异',
  matched: '已译',
  all: '全部',
} as const
export const filters = ['missing', 'changed', 'differences', 'all'] as const

function review(row: TranslationRow): Entry {
  const page = row.page
  const diff = pageDifferences(row.original, row.translated)
  if (!diff.length) return { page, state: 'matched', hint: row.translated.slice(0, 65) }
  const first = diff[0]
  const prefix = first.paragraph ? '第 ' + first.paragraph + ' 段 · ' : ''
  const label = first.side === 'added' ? '译文多出' : '译文缺少'
  return {
    page,
    state: 'differences',
    hint:
      prefix +
      label +
      ' ' +
      first.value.slice(0, 65) +
      (diff.length > 1 ? ' 等 ' + diff.length + ' 项' : ''),
  }
}

function summary(rows: Entry[]) {
  const counts = { all: rows.length, changed: 0, missing: 0, matched: 0, differences: 0 }
  for (const row of rows) counts[row.state]++
  return counts
}

export function useReview(props: ReviewProps) {
  const expanded = ref(false)
  const working = ref(false)
  const entries = shallowRef<Entry[]>([])
  const filter = ref<(typeof filters)[number]>('all')
  const offset = ref(0)
  const size = 5
  const cache = new Map<number, Memo>()
  const counts = computed(() => summary(entries.value))
  const filtered = computed(() =>
    filter.value === 'all'
      ? entries.value
      : entries.value.filter((row) => row.state === filter.value),
  )
  const visibleRows = computed(() => filtered.value.slice(offset.value, offset.value + size))
  watch(filter, () => {
    offset.value = 0
  })

  watch(
    () => [expanded.value, props.visible, props.rows, props.pages, props.rejected],
    (_, __, cleanup) => {
      working.value = false
      if (!expanded.value || !props.visible) return
      const rows = new Map(props.rows.map((row) => [row.page, row]))
      const failed = new Map(props.rejected.map((r) => [r.page, r.reason]))
      const result: Entry[] = []
      let cursor = 1
      let timer: number | undefined
      working.value = true
      cleanup(() => window.clearTimeout(timer))

      function inspect(page: number): Entry {
        const row = rows.get(page)
        if (!row) return { page, state: 'missing', hint: failed.get(page) || '尚无已保存译文' }
        if (row.source_changed)
          return { page, state: 'changed', hint: failed.get(page) || '需按当前原文重新翻译' }
        const prior = cache.get(page)
        if (prior?.revision === row.revision) return prior.entry
        const entry = review(row)
        cache.set(page, { revision: row.revision, entry })
        return entry
      }

      function slice() {
        const until = performance.now() + 7
        do {
          result.push(inspect(cursor++))
        } while (cursor <= props.pages && performance.now() < until)
        if (cursor <= props.pages) {
          timer = window.setTimeout(slice, 0)
          return
        }
        entries.value = result
        working.value = false
        if (offset.value >= filtered.value.length) offset.value = 0
      }
      if (props.pages) slice()
      else {
        entries.value = []
        working.value = false
      }
    },
  )
  return { expanded, working, filter, counts, filtered, visibleRows, offset, size }
}
