import { ref, shallowRef, onBeforeUnmount } from 'vue'
import { readSnapshot, type Snapshot } from './source'
import type { Candidate, Reader } from './discovery'

type FilePicker = (options: {
  multiple: boolean
  types: { description: string; accept: Record<string, string[]> }[]
}) => Promise<FileSystemFileHandle[]>

export function useLiveLog() {
  const picker = (window as Window & { showOpenFilePicker?: FilePicker }).showOpenFilePicker
  const handle = shallowRef<Reader>()
  const path = ref('')
  const log = shallowRef<Snapshot>()
  const busy = ref(false)
  const paused = ref(false)
  const failure = ref('')
  const manual = ref<HTMLInputElement>()
  let generation = 0
  let polls = 0

  async function update(force = false, file?: File) {
    if (busy.value || (!handle.value && !file)) return
    const current = generation
    busy.value = true
    try {
      const input = file ?? (await handle.value!.getFile())
      if (current !== generation) return
      const state = await readSnapshot(log.value, input, force || ++polls % 15 === 0)
      if (current !== generation) return
      log.value = state
      failure.value = ''
    } catch (e) {
      if (current !== generation) return
      failure.value =
        e instanceof DOMException
          ? '文件暂不可读，请重新授权或手动刷新。'
          : e instanceof Error
            ? e.message
            : '请重新选择训练日志'
    } finally {
      if (current === generation) busy.value = false
    }
  }

  function stopReading() {
    generation++
    busy.value = false
  }

  function reset() {
    stopReading()
    polls = 0
    path.value = ''
    failure.value = ''
    handle.value = undefined
    log.value = undefined
    paused.value = false
  }

  function track(item: Candidate) {
    reset()
    path.value = item.path
    if ('reader' in item) handle.value = item.reader
    return update(true, 'file' in item ? item.file : undefined)
  }

  function pause() {
    paused.value = !paused.value
    if (paused.value) stopReading()
    else update(true)
  }

  async function choose() {
    if (!picker) return manual.value?.click()
    const current = generation
    try {
      const [selected] = await picker.call(window, {
        multiple: false,
        types: [{ description: 'CSV 训练日志', accept: { 'text/csv': ['.csv'] } }],
      })
      if (current !== generation) return
      reset()
      handle.value = selected
      await update(true)
    } catch (e) {
      if (current !== generation) return
      if (e instanceof DOMException && e.name === 'AbortError') return
      failure.value = '自动读取未获授权，可以选择「手动刷新文件」。'
    }
  }

  function pickManual() {
    const file = manual.value?.files?.[0]
    if (!file) return
    manual.value!.value = ''
    if (path.value) reset()
    else stopReading()
    handle.value = undefined
    paused.value = false
    update(true, file)
  }

  const timer = window.setInterval(() => {
    if (handle.value && !paused.value) update()
  }, 2000)
  onBeforeUnmount(() => {
    clearInterval(timer)
    stopReading()
  })
  return {
    path,
    reset,
    track,
    automatic: !!picker,
    handle,
    log,
    paused,
    busy,
    failure,
    manual,
    pickManual,
    pause,
    choose,
    update,
  }
}
