import { onBeforeUnmount, ref, shallowRef } from 'vue'
import { discover, discoverFiles, type Directory, type Discovery } from './discovery'

type FolderPicker = (options: { mode: 'read' }) => Promise<Directory>

export function useDirectory(onSelect: () => void) {
  const picker = (window as Window & { showDirectoryPicker?: FolderPicker }).showDirectoryPicker
  const input = ref<HTMLInputElement>()
  const result = shallowRef<Discovery>()
  const scanning = ref(false)
  const linked = ref(false)
  const problem = ref('')
  let folder: Directory | undefined
  let controller: AbortController | undefined
  let disposed = false

  function replace(root?: Directory) {
    controller?.abort()
    folder = root
    linked.value = !!root
    result.value = undefined
    problem.value = ''
    onSelect()
  }

  async function scan() {
    if (!folder) return input.value?.click()
    controller?.abort()
    const next = new AbortController()
    controller = next
    scanning.value = true
    problem.value = ''
    try {
      const report = await discover(folder, next.signal, result.value)
      if (!next.signal.aborted) result.value = report
    } catch {
      if (!next.signal.aborted) problem.value = '无法读取所选目录，请重新授权或选择其他目录。'
    } finally {
      if (controller === next) scanning.value = false
    }
  }

  async function choose() {
    if (!picker) return input.value?.click()
    try {
      const root = await picker.call(window, { mode: 'read' })
      if (disposed) return
      replace(root)
      await scan()
    } catch (e) {
      if (disposed || (e instanceof DOMException && e.name === 'AbortError')) return
      problem.value = '未获得目录访问权限，可改用文件夹选择。'
    }
  }

  function readFiles() {
    const files = input.value?.files
    if (!files?.length) return
    replace()
    result.value = discoverFiles(files)
    input.value!.value = ''
  }

  function stop() {
    controller?.abort()
    scanning.value = false
  }
  onBeforeUnmount(() => {
    disposed = true
    stop()
  })
  return { input, result, scanning, linked, problem, choose, scan, stop, readFiles }
}
