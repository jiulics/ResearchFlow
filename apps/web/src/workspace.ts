import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { api, errorText, type Detail, type Run } from './api'
import { sampleData, samples } from './samples'

type View = { ids: number[]; metric: string; epoch: number }
const viewKey = 'researchflow.view.v1'

function remembered(): View | undefined {
  try {
    const view = JSON.parse(localStorage.getItem(viewKey) ?? 'null')
    if (Array.isArray(view?.ids) && view.ids.every(Number.isSafeInteger)) return view
  } catch { /* The service still persists experiments if browser storage is unavailable. */ }
}

function comparisonWarning(runs: Run[]) {
  if (runs.length < 2) return ''
  const warnings: string[] = []
  for (const [key, title] of [['dataset', '数据集'], ['evaluation', '评估设置']] as const) {
    const [a, b] = runs.map(run => run[key])
    if (!a || !b) warnings.push(title + '未填全')
    else if (a !== b) warnings.push(title + '不一致')
  }
  if (runs[0].sha256 === runs[1].sha256) warnings.push('文件内容相同')
  return warnings.length ? warnings.join('、') + '，请核对后再比较。' : ''
}

export function displayValue(value: number | null | undefined) {
  if (value === undefined) return '未记录'
  if (value === null) return '缺失'
  return Number(value.toFixed(4)) === value ? value.toFixed(4) : String(value)
}

export function useWorkspace() {
  const runs = shallowRef<Run[]>([])
  const active = shallowRef<Detail[]>([])
  const ids = computed(() => active.value.map(run => run.id))
  const ready = ref(false)
  const busy = ref(false)
  const error = ref('')
  const metric = ref('')
  const epoch = ref(0)
  const common = computed(() => {
    const [first, second] = active.value
    if (!first) return []
    if (!second) return first.metrics
    const available = new Set(second.metrics)
    return first.metrics.filter(m => available.has(m))
  })
  const warning = computed(() => comparisonWarning(active.value))
  const epochs = computed(() => {
    const union = new Set<number>()
    for (const run of active.value) for (const row of run.rows) union.add(row.epoch)
    return [...union].sort((a, b) => a - b)
  })
  const rows = computed(() => active.value.map(run => new Map(run.rows.map(row => [row.epoch, row]))))
  const index = computed(() => epochs.value.indexOf(epoch.value))

  watch([ids, metric, epoch], () => {
    try {
      localStorage.setItem(viewKey, JSON.stringify({ ids: ids.value, metric: metric.value, epoch: epoch.value }))
    } catch { /* Optional browser preference. */ }
  })

  async function act(operation: () => Promise<void>) {
    if (busy.value) return
    busy.value = true
    error.value = ''
    try { await operation() }
    catch (e) { error.value = errorText(e) }
    finally { busy.value = false }
  }

  async function select(next: number[], view?: View) {
    const preferred = view?.metric ?? metric.value
    const target = view?.epoch ?? epoch.value
    const hadActive = active.value.length > 0
    active.value = await Promise.all(next.map(id => active.value.find(run => run.id === id) ?? api.get(id)))
    metric.value = common.value.includes(preferred) ? preferred :
      common.value.find(m => m === 'metrics/mAP50-95(B)') ?? common.value[0] ?? ''
    epoch.value = (view || hadActive) && epochs.value.includes(target) ? target : epochs.value.at(-1) ?? 0
  }

  async function load() {
    runs.value = await api.list()
    const saved = remembered()
    const valid = saved?.ids.filter(id => runs.value.some(run => run.id === id)).slice(0, 2) ?? []
    if (saved && (valid.length || saved.ids.length === 0)) {
      await select(valid, saved)
    } else {
      const recent = runs.value.slice(0, 2).reverse()
      const initial = recent.map(run => run.id)
      const pair = samples.every(sample => recent.some(run => run.sha256 === sample.hash))
      await select(initial, pair ? { ids: initial, metric: 'metrics/mAP50-95(B)', epoch: 74 } : undefined)
    }
    ready.value = true
  }

  function toggle(run: Run) {
    const next = ids.value.includes(run.id) ? ids.value.filter(id => id !== run.id) :
      [...ids.value.slice(-1), run.id]
    return act(() => select(next))
  }

  function imported(run: Run) {
    runs.value = [run, ...runs.value]
    return act(() => select([...ids.value.slice(-1), run.id]))
  }

  function loadSamples() {
    return act(async () => {
      const chosen: number[] = []
      for (const sample of samples) {
        let run = runs.value.find(item => item.sha256 === sample.hash && item.name === sample.name)
        if (!run) {
          run = await api.import(sampleData(sample))
          runs.value = [run, ...runs.value]
        }
        chosen.push(run.id)
      }
      await select(chosen, { ids: chosen, metric: 'metrics/mAP50-95(B)', epoch: 74 })
    })
  }

  async function remove(run: Run) {
    await api.remove(run.id)
    runs.value = runs.value.filter(item => item.id !== run.id)
    const remaining = ids.value.filter(id => id !== run.id)
    if (!remaining.length && runs.value[0]) remaining.push(runs.value[0].id)
    await act(() => select(remaining))
  }

  function download() { return act(() => api.download(ids.value, metric.value)) }
  function reload() { return act(load) }
  onMounted(reload)
  return {
    active, runs, ids, ready, busy, error, metric, epoch, common, warning, epochs, rows, index,
    toggle, imported, loadSamples, remove, download, reload,
  }
}
