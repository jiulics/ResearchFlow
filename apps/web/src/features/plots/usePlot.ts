import { computed, ref, reactive, shallowRef, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { json, errorText } from '../../api/http'
import { api } from '../../api/runs'
import type { Run } from '../../types/experiment'
import { download } from '../shared'
import { defaults, type Series, type Plot, type Preview } from './models'

export function usePlot() {
  const route = useRoute()
  const runs = shallowRef<Run[]>([])
  const series = ref<Series[]>([])
  const style = reactive(defaults())
  const metric = ref('')
  const busy = ref(false)
  const saving = ref(false)
  const format = ref('svg')
  const failure = ref('')
  const saveError = ref('')
  const preview = shallowRef<Preview>()
  const selected = computed(() =>
    series.value.map((item) => runs.value.find((r) => r.id === item.id)!),
  )
  const common = computed(
    () =>
      selected.value[0]?.metrics.filter((key) =>
        selected.value.every((r) => r.metrics.includes(key)),
      ) ?? [],
  )
  const plot = computed<Plot>(() => ({ ...style, series: series.value, metric: metric.value }))

  watch(common, (list) => {
    if (!list.includes(metric.value))
      metric.value = list.find((m) => m === 'metrics/mAP50-95(B)') ?? list[0] ?? ''
  })

  function toggle(id: number) {
    const index = series.value.findIndex((s) => s.id === id)
    if (index >= 0) series.value.splice(index, 1)
    else if (series.value.length < 8) series.value.push({ id, label: '', group: '' })
  }

  async function load() {
    try {
      runs.value = await api.list()
      const requested = String(route.query.runs || '')
        .split(',')
        .map(Number)
      const linked = runs.value.filter((r) => requested.includes(r.id)).reverse()
      const initial = linked.length ? linked : runs.value.slice(0, 2).reverse()
      for (const run of initial) toggle(run.id)
    } catch (e) {
      failure.value = errorText(e)
    }
  }

  watch(
    plot,
    (options, _, cleanup) => {
      const controller = new AbortController()
      saveError.value = ''
      failure.value = ''
      preview.value = undefined
      busy.value = Boolean(options.metric)
      if (!options.metric) return
      const timer = setTimeout(async () => {
        try {
          const result = await json<Preview>('/plots/preview', {
            signal: controller.signal,
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(options),
          })
          if (!controller.signal.aborted) preview.value = result
        } catch (e) {
          if (!controller.signal.aborted) failure.value = errorText(e)
        } finally {
          if (!controller.signal.aborted) busy.value = false
        }
      }, 350)
      cleanup(() => {
        controller.abort()
        clearTimeout(timer)
      })
    },
    { deep: true },
  )

  function imported(run: Run) {
    runs.value = [run, ...runs.value]
    series.value = [{ id: run.id, label: '', group: '' }]
  }
  function restore(config: Plot) {
    const { series: members, metric: field, ...options } = config
    series.value = members.map((s) => ({ ...s }))
    metric.value = field
    Object.assign(style, defaults(), options, { palette: [...options.palette] })
  }
  async function exportFile() {
    saving.value = true
    saveError.value = ''
    try {
      await download('/plots/export', 'researchflow.' + format.value, {
        ...plot.value,
        format: format.value,
      })
    } catch (e) {
      saveError.value = errorText(e)
    } finally {
      saving.value = false
    }
  }
  onMounted(load)
  return {
    runs,
    series,
    style,
    metric,
    format,
    busy,
    saving,
    failure,
    saveError,
    preview,
    common,
    toggle,
    exportFile,
    imported,
    restore,
    plot,
  }
}
