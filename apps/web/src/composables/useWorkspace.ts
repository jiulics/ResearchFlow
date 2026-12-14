import { viewStorage } from '../api/workspaceMode'
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api/runs'
import { errorText } from '../api/http'
import type { Budget, Detail, Run } from '../types/experiment'
import { exampleSelection, sampleData, samples } from '../data/samples'

type View = { ids: number[]; metric: string; epoch: number }
const viewKey = 'researchflow.view.v1'

function remembered(): View | undefined {
  try {
    const view = JSON.parse(viewStorage.getItem(viewKey) ?? 'null')
    if (Array.isArray(view?.ids) && view.ids.every(Number.isSafeInteger)) return view
  } catch {
    /* The service still persists experiments if browser storage is unavailable. */
  }
}

export function useWorkspace() {
  const route = useRoute()
  const runs = shallowRef<Run[]>([])
  const active = shallowRef<Detail[]>([])
  const ids = computed(() => active.value.map((run) => run.id))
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
    return first.metrics.filter((m) => available.has(m))
  })
  const epochs = computed(() => {
    const union = new Set<number>()
    for (const run of active.value) for (const row of run.rows) union.add(row.epoch)
    return [...union].sort((a, b) => a - b)
  })

  watch([ids, metric, epoch], () => {
    try {
      viewStorage.setItem(
        viewKey,
        JSON.stringify({ ids: ids.value, metric: metric.value, epoch: epoch.value }),
      )
    } catch {
      /* Optional browser preference. */
    }
  })

  async function act(operation: () => Promise<void>) {
    if (busy.value) return
    busy.value = true
    error.value = ''
    try {
      await operation()
    } catch (e) {
      error.value = errorText(e)
    } finally {
      busy.value = false
    }
  }

  async function select(next: number[], view?: Pick<View, 'metric' | 'epoch'>) {
    const preferred = view?.metric ?? metric.value
    const target = view?.epoch ?? epoch.value
    const hadActive = active.value.length > 0
    active.value = await Promise.all(
      next.map((id) => active.value.find((run) => run.id === id) ?? api.get(id)),
    )
    metric.value = common.value.includes(preferred)
      ? preferred
      : (common.value.find((m) => m === exampleSelection.metric) ?? common.value[0] ?? '')
    epoch.value =
      (view || hadActive) && epochs.value.includes(target) ? target : (epochs.value.at(-1) ?? 0)
  }

  async function load() {
    runs.value = await api.list()
    const linked = runs.value.find((run) => run.id === Number(route.query.run))
    if (linked) {
      const requested = String(route.query.metric || '')
      const target = Number(route.query.epoch)
      const view =
        linked.metrics.includes(requested) && Number.isSafeInteger(target)
          ? { metric: requested, epoch: target }
          : undefined
      await select([linked.id], view)
      ready.value = true
      return
    }
    const saved = remembered()
    const valid =
      saved?.ids.filter((id) => runs.value.some((run) => run.id === id)).slice(0, 2) ?? []
    if (saved && (valid.length || saved.ids.length === 0)) {
      await select(valid, saved)
    } else {
      const recent = runs.value.slice(0, 2).reverse()
      const initial = recent.map((run) => run.id)
      const pair = samples.every((sample) => recent.some((run) => run.sha256 === sample.hash))
      await select(initial, pair ? exampleSelection : undefined)
    }
    ready.value = true
  }

  function toggle(run: Run) {
    const next = ids.value.includes(run.id)
      ? ids.value.filter((id) => id !== run.id)
      : [...ids.value.slice(-1), run.id]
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
        let run = runs.value.find(
          (item) => item.sha256 === sample.hash && item.name === sample.name,
        )
        if (!run) {
          run = await api.import(sampleData(sample))
          runs.value = [run, ...runs.value]
        }
        chosen.push(run.id)
      }
      await select(chosen, exampleSelection)
    })
  }

  async function remove(run: Run) {
    await api.remove(run.id)
    runs.value = runs.value.filter((item) => item.id !== run.id)
    const remaining = ids.value.filter((id) => id !== run.id)
    if (!remaining.length && runs.value[0]) remaining.push(runs.value[0].id)
    await act(() => select(remaining))
  }

  function download(budget?: Budget) {
    return act(() => api.download(ids.value, metric.value, budget))
  }
  function reload() {
    return act(load)
  }
  onMounted(reload)
  watch(
    () => route.fullPath,
    () => {
      if (route.name === 'experiments' && route.query.run) void reload()
    },
  )
  return {
    active,
    runs,
    ids,
    ready,
    busy,
    error,
    metric,
    epoch,
    common,
    epochs,
    toggle,
    imported,
    loadSamples,
    remove,
    download,
    reload,
  }
}
