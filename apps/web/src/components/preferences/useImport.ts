import { onBeforeUnmount, ref, shallowRef } from 'vue'
import { errorText } from '../../api/http'
import { confirmRestore, inspectBackup, restoreExternal, type Preview } from './backupImport'
import { applyStaged, discard, large, stage } from './largeBackup'

export function useImport(setBusy: (value: boolean) => void, restored: (name: string) => void) {
  const picker = ref<HTMLInputElement>()
  const selected = shallowRef<File>()
  const preview = ref<Preview>()
  const progress = ref('')
  const reading = ref(false)
  const error = ref('')
  let controller: AbortController | undefined
  let restoring = false

  function stop() {
    controller?.abort()
    reading.value = false
  }

  function clear() {
    stop()
    if (preview.value?.staged && !restoring) void discard(preview.value.ticket)
    preview.value = undefined
    selected.value = undefined
    error.value = ''
  }
  onBeforeUnmount(clear)

  async function perform(message: string, action: () => Promise<void>) {
    progress.value = message
    setBusy(true)
    try {
      await action()
    } catch (e) {
      const cancelled = controller?.signal.aborted
      clear()
      if (!cancelled) error.value = errorText(e)
    } finally {
      controller = undefined
      reading.value = false
      progress.value = ''
      setBusy(false)
    }
  }

  function indicate(percent: number) {
    reading.value = percent < 100
    progress.value = reading.value
      ? '正在读取备份 · ' + percent + '%'
      : '正在核对文件、重建索引并校验关联…'
  }

  async function inspect() {
    const file = picker.value?.files?.[0]
    if (!file || !picker.value) return
    picker.value.value = ''
    clear()
    if (file.size > 8 * 1024 ** 3) {
      error.value = '请选择 8 GiB 以内的工作库备份。'
      return
    }
    await perform('正在只读预检备份…', async () => {
      controller = new AbortController()
      if (file.size > large) {
        indicate(0)
        preview.value = await stage(file, controller.signal, indicate)
      } else {
        preview.value = await inspectBackup(file)
      }
      selected.value = file
    })
  }

  async function restore() {
    const file = selected.value
    const metadata = preview.value
    if (!file || !metadata || !confirmRestore(file.name)) return
    restoring = true
    await perform('正在复核备份、创建原库恢复点并恢复数据…', async () => {
      const result = metadata.staged
        ? await applyStaged(metadata)
        : await restoreExternal(file, metadata)
      restored(result.previous.name)
    })
    restoring = false
  }

  return { picker, selected, preview, progress, reading, error, stop, inspect, clear, restore }
}
