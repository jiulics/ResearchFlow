import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { errorText, json, request } from '../../../api/http'
import { send } from '../../shared'
import { endStates, tail } from './types'
import type { Chunk, Reading, Snapshot, Target, Watch } from './types'

export function useWatches(serverId: number) {
  const base = '/servers/' + serverId + '/watches'
  const items = ref<Watch[]>([])
  const selected = ref(0)
  const current = computed(() => items.value.find((item) => item.id === selected.value))
  const history = ref<Snapshot[]>([])
  const chunk = ref<Chunk>()
  const output = ref('')
  const busy = ref(false)
  const error = ref('')
  const adding = ref(false)
  const automatic = ref(false)
  let loaded = false
  let timer: number | undefined

  function schedule() {
    window.clearTimeout(timer)
    if (automatic.value && !busy.value) {
      timer = window.setTimeout(
        () => {
          if (document.hidden) schedule()
          else void refresh()
        },
        chunk.value?.more && !error.value ? 1000 : 10000,
      )
    }
  }
  watch(automatic, schedule)
  onBeforeUnmount(() => {
    automatic.value = false
    window.clearTimeout(timer)
  })

  async function run(action: () => Promise<void>) {
    if (busy.value) return
    busy.value = true
    error.value = ''
    try {
      await action()
    } catch (e) {
      error.value = errorText(e)
    } finally {
      busy.value = false
      schedule()
    }
  }

  async function select(id: number) {
    automatic.value = false
    selected.value = id
    chunk.value = undefined
    output.value = ''
    history.value = []
    adding.value = !id
    if (id) history.value = await json<Snapshot[]>(base + '/' + id + '/samples')
  }
  function toggle(open: boolean) {
    if (!open) automatic.value = false
    else if (!loaded)
      void run(async () => {
        items.value = await json<Watch[]>(base)
        await select(items.value[0]?.id || 0)
        loaded = true
      })
  }
  function addMode(show: boolean) {
    automatic.value = false
    adding.value = show
    error.value = ''
  }
  function apply(reading: Reading) {
    const updated = reading.watch
    items.value = items.value.map((w) => (w.id === updated.id ? updated : w))
    history.value = [...history.value.slice(-239), updated.latest]
    if (reading.chunk) {
      chunk.value = reading.chunk
      output.value = tail(output.value, reading.chunk)
    }
    if (!['observed', 'disconnected'].includes(updated.latest.state)) automatic.value = false
  }
  function attach(target: Target) {
    return run(async () => {
      const reading = await send<Reading>(base, { ...target, confirmed: 'read-only' })
      await select(0)
      selected.value = reading.watch.id
      items.value.unshift(reading.watch)
      adding.value = false
      apply(reading)
    })
  }
  function refresh() {
    return run(async () => {
      const item = current.value
      if (!item || endStates.includes(item.latest.state)) return
      const { cursor = 0, file_id = '', stamp = '' } = chunk.value || {}
      const body = { pid: item.pid, cursor, file_id, stamp }
      try {
        apply(await send<Reading>(base + '/' + item.id + '/follow', body))
      } catch (e) {
        // The server records interrupted SSH attempts separately from identity failures.
        const records = await json<Watch[]>(base)
        const latest = records.find((w) => w.id === item.id)
        if (
          latest?.latest.state === 'disconnected' &&
          (item.latest.state !== 'disconnected' ||
            latest.latest.sampled_at !== item.latest.sampled_at)
        ) {
          apply({ watch: latest, chunk: null })
        } else automatic.value = false
        throw e
      }
    })
  }
  function remove() {
    const item = current.value
    if (!item || !window.confirm('从本地移除「' + item.name + '」及采样记录？远程进程会继续运行。'))
      return
    automatic.value = false
    return run(async () => {
      await request(base + '/' + item.id, { method: 'DELETE' })
      items.value = items.value.filter((w) => w.id !== item.id)
      await select(items.value[0]?.id || 0)
    })
  }
  return {
    items,
    current,
    history,
    output,
    chunk,
    busy,
    error,
    automatic,
    adding,
    toggle,
    addMode,
    attach,
    refresh,
    remove,
    choose: (id: number) => run(() => select(id)),
  }
}
