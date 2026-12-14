import { computed, ref, watch } from 'vue'
import { navigation } from '../../router'
import { errorText, json } from '../../api/http'
import { names, type Kind, type Summary } from '../projects/models'
import { target } from '../projects/links'

type Entry = { category: string; title: string; to: string }
type Match = Summary & { kind: Kind | 'projects' }

function entry(row: Match): Entry {
  if (row.kind === 'projects')
    return { title: row.name, category: '项目', to: '/projects/' + row.id }
  let title = row.name
  if (row.kind === 'plots') title += ' · v' + row.version
  if (row.kind === 'jobs') title += ' · ' + String(row.id).slice(0, 8)
  return { title, category: names[row.kind], to: target(row.kind, row) }
}

function shortcuts(term: string): Entry[] {
  const text = term.trim().normalize('NFKC').toLowerCase()
  return navigation
    .map((route) => ({ category: '导航', title: route.meta?.title || '', to: route.path }))
    .filter((row) => (row.title + row.category).toLowerCase().includes(text))
}

export function useFinder(go: (row: Entry) => void) {
  const opened = ref(false)
  const composing = ref(false)
  const query = ref('')
  const busy = ref(false)
  const error = ref('')
  const selected = ref(0)
  const matches = ref<Entry[]>([])
  const results = computed(() => [...shortcuts(query.value), ...matches.value].slice(0, 32))
  let submitWhenReady = false

  function choose(index = selected.value) {
    if (composing.value) return
    const item = results.value[index]
    if (item) go(item)
    else submitWhenReady = busy.value
  }

  // Invalidate immediately, including the debounce interval and IME composition.
  watch(
    [opened, query, composing],
    ([active, text, ime], _, cleanup) => {
      selected.value = 0
      matches.value = []
      error.value = ''
      submitWhenReady = false
      busy.value = active && !ime
      if (!busy.value) return
      const controller = new AbortController()
      const { signal } = controller
      const timer = window.setTimeout(
        async () => {
          try {
            const found = await json<{ items: Match[] }>('/projects/search', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ q: text.trim() }),
              signal,
            })
            if (signal.aborted) return
            matches.value = found.items.map(entry)
            if (submitWhenReady) choose()
          } catch (e) {
            if (!signal.aborted) error.value = errorText(e)
          } finally {
            if (!signal.aborted) busy.value = false
          }
        },
        text.trim() ? 110 : 0,
      )
      cleanup(() => {
        window.clearTimeout(timer)
        controller.abort()
      })
    },
    { flush: 'sync' },
  )

  return { opened, composing, query, results, busy, error, selected, choose }
}
