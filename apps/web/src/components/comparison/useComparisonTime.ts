import { computed, ref, watch, type Ref } from 'vue'
import type { Budget, Detail, TimeUnit } from '../../types/experiment'
import { align, reading } from './elapsed'

type Selection = { active: Detail[]; epochs: number[]; common: string[] }

export function useComparisonTime(props: Selection, metric: Ref<string>, epoch: Ref<number>) {
  const enabled = ref(false)
  const units = ref<(TimeUnit | '')[]>([])
  const seconds = ref(0)
  const result = computed(() => (enabled.value ? align(props.active, units.value) : {}))
  const timing = computed(() => result.value.timing)
  const problem = computed(() => result.value.problem)
  const canCompare = computed(
    () =>
      props.active.some((run) => run.metrics.includes('time')) &&
      props.common.some((key) => key !== 'time'),
  )
  const metrics = computed(() =>
    timing.value ? props.common.filter((key) => key !== 'time') : props.common,
  )
  const positions = computed(() => timing.value?.ticks ?? props.epochs)
  const position = computed({
    get: () => (timing.value ? seconds.value : epoch.value),
    set: (value: number) => {
      if (timing.value) seconds.value = value
      else epoch.value = value
    },
  })
  const budget = computed<Budget | undefined>(() =>
    timing.value ? { seconds: seconds.value, units: timing.value.units } : undefined,
  )
  const epochMaps = computed(() =>
    props.active.map((run) => new Map(run.rows.map((row) => [row.epoch, row]))),
  )
  const cards = computed(() =>
    props.active.map((run, i) => {
      const clock = timing.value
      const selected = clock ? reading(run.rows, clock.coordinates[i], seconds.value) : undefined
      const row = clock ? selected?.row : epochMaps.value[i].get(epoch.value)
      return { run, row, time: selected?.time, value: row?.values[metric.value] }
    }),
  )
  const markers = computed(() =>
    cards.value.map(({ row, time, value }) =>
      row && value != null ? ([time ?? row.epoch, value] as [number, number]) : undefined,
    ),
  )

  watch(
    () => props.active,
    () => {
      // A different file may use a different time unit. Deep links always start at their epoch.
      enabled.value = false
      units.value = []
    },
  )
  watch(timing, (clock) => {
    if (!clock) return
    seconds.value = clock.ticks.at(-1)!
    if (metric.value === 'time') metric.value = metrics.value[0]
  })

  return {
    enabled,
    units,
    timing,
    problem,
    canCompare,
    metrics,
    positions,
    position,
    budget,
    cards,
    markers,
  }
}
