import { computed, onBeforeUnmount, ref, shallowRef } from 'vue'
import { commit, decision, type Destination, type Saved, type Selection } from './commit'
import { incoming, resolveEntries, reusable, type Selections } from './targets'
import { pairPdfs } from './pairing'
import { emptyBatch, scan } from './preview'

export function useFileImport(reload: () => Promise<void>) {
  const files = shallowRef<File[]>([])
  const batch = shallowRef(emptyBatch())
  const selected = ref<Selection>({})
  const reuse = ref<Selections>({})
  const entries = computed(() => incoming(batch.value))
  const choices = computed(() => reusable(batch.value, entries.value))
  const resolved = computed(() => resolveEntries(entries.value, choices.value, reuse.value))
  const pairs = computed(() => pairPdfs(batch.value.pdfs, resolved.value))
  const errors = ref<string[]>([])
  const failures = ref<string[]>([])
  const progress = ref('')
  const loading = ref(false)
  const saved = new Map<number, Saved>()
  let controller: AbortController | undefined

  function clear() {
    controller?.abort()
    controller = undefined
    files.value = []
    batch.value = emptyBatch()
    selected.value = {}
    reuse.value = {}
    progress.value = ''
    loading.value = false
    failures.value = []
    errors.value = []
    saved.clear()
  }

  async function select(event: Event) {
    clear()
    files.value = [...((event.target as HTMLInputElement).files ?? [])].filter((f) =>
      /\.(pdf|bib|bibtex|ris|json)$/i.test(f.name),
    )
    if (!files.value.length) return
    controller = new AbortController()
    const { signal } = controller
    loading.value = true
    const update = (done: number) => {
      progress.value = '正在核对 ' + done + ' / ' + files.value.length
    }
    update(0)
    const result = await scan(files.value, signal, update)
    if (signal.aborted) return
    batch.value = result.batch
    errors.value = result.errors
    progress.value = ''
    loading.value = false
  }

  async function saveFiles(destination: Destination) {
    if (loading.value) throw new Error('正在核对文件，请稍候。')
    if (!batch.value.books.length && !batch.value.pdfs.length)
      throw new Error('请选择有效的 PDF、BibTeX、RIS 或 JSON 文件。')
    if (pairs.value.some((pair) => !decision(pair, selected.value))) {
      throw new Error('请核对有冲突的 PDF，选择所属题录、单独建档或跳过。')
    }
    const result = await commit(
      batch.value,
      resolved.value,
      pairs.value,
      selected.value,
      destination,
      saved,
      (text) => (progress.value = text),
    )
    await reload()
    failures.value = result.errors
    if (result.errors.length) {
      progress.value = result.summary
      throw new Error('有 ' + result.errors.length + ' 个文件导入失败，再次提交仅重试失败项')
    }
    return (
      result.summary + (errors.value.length ? '，解析失败 ' + errors.value.length + ' 个文件' : '')
    )
  }

  onBeforeUnmount(() => controller?.abort())
  return {
    files,
    select,
    clear,
    resolved,
    choices,
    reuse,
    pairs,
    selected,
    errors,
    failures,
    progress,
    loading,
    saveFiles,
  }
}
