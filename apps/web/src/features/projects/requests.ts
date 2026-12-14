import { computed, onScopeDispose, ref, shallowRef, watch } from 'vue'
import { errorText, json } from '../../api/http'
import type { Page } from './models'

export function projectQuery<T>(source: () => string) {
  const data = shallowRef<T>()
  const busy = ref(false)
  const failure = ref('')
  let revision = 0
  async function reload() {
    const ticket = ++revision
    const path = source()
    if (!path) {
      busy.value = false
      return
    }
    busy.value = true
    failure.value = ''
    try {
      const result = await json<T>(path)
      if (ticket === revision) data.value = result
    } catch (e) {
      if (ticket === revision) {
        data.value = undefined
        failure.value = errorText(e)
      }
    } finally {
      if (ticket === revision) busy.value = false
    }
  }
  watch(source, reload, { immediate: true })
  return { data, busy, failure, reload }
}

export function usePage<T, Extra = unknown>(source: () => string) {
  const page = ref(1)
  watch(
    source,
    () => {
      page.value = 1
    },
    { flush: 'sync' },
  )
  const path = computed(() => {
    const url = source()
    return url ? url + (url.includes('?') ? '&' : '?') + 'page=' + page.value : ''
  })
  return { page, ...projectQuery<Page<T> & Extra>(() => path.value) }
}

export function useSearch() {
  const input = ref('')
  const query = ref('')
  let timer = 0
  watch(input, (text) => {
    window.clearTimeout(timer)
    if (!text) query.value = ''
    else
      timer = window.setTimeout(() => {
        query.value = text.trim()
      }, 90)
  })
  onScopeDispose(() => window.clearTimeout(timer))
  return { input, query }
}
