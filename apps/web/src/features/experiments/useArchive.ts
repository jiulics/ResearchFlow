import { ref, computed, watch } from 'vue'
import { errorText, json } from '../../api/http'
import type { Run, Source } from '../../types/experiment'
import { send } from '../shared'
import { useArchiveSelection } from './useArchiveSelection'
import { useRunDrafts, type Metadata } from './useRunDrafts'

type Ranked = { id: number; name: string; value: number | null; source: Source | null }

export function useArchive(props: { runs: Run[] }) {
  const metric = ref(''),
    mode = ref('best'),
    direction = ref('max'),
    epoch = ref<number | ''>(1)
  const records = ref<Record<number, Metadata>>({})
  const ready = ref(false)
  const error = ref('')
  const selection = useArchiveSelection(props, records, ready)
  const { ids, key } = selection
  const ranked = ref<Ranked[]>([])
  const ranking = ref(false)
  const rankError = ref('')
  const endpoint = '/experiment-details'
  const metrics = computed(() => [
    ...new Set(props.runs.filter((r) => ids.value.includes(r.id)).flatMap((r) => r.metrics)),
  ])
  const fields = computed(() => [
    ...new Set(ids.value.flatMap((id) => Object.keys(records.value[id]?.parameters || {}))),
  ])
  const canRank = computed(
    () =>
      !!metric.value &&
      ids.value.length > 0 &&
      !ranking.value &&
      (mode.value !== 'epoch' || (Number.isSafeInteger(epoch.value) && Number(epoch.value) >= 0)),
  )

  watch(
    () => props.runs,
    async (_, __, onCleanup) => {
      let stale = false
      onCleanup(() => {
        stale = true
      })
      ready.value = false
      error.value = ''
      try {
        const details = await json<Record<number, Metadata>>(endpoint)
        if (stale) return
        records.value = details
        ready.value = true
      } catch (e) {
        if (!stale) error.value = errorText(e)
      }
    },
    { immediate: true },
  )

  let generation = 0
  watch(
    [ids, mode, metric, epoch, direction],
    () => {
      generation++
      ranked.value = []
      ranking.value = false
      rankError.value = ''
      if (!metrics.value.includes(metric.value)) metric.value = metrics.value[0] || ''
    },
    { flush: 'sync' },
  )

  async function rank() {
    if (!canRank.value) return
    const request = ++generation
    ranking.value = true
    rankError.value = ''
    ranked.value = []
    try {
      const rows = await send<Ranked[]>(endpoint + '/ranking', {
        metric: metric.value,
        runs: [...ids.value],
        mode: mode.value,
        epoch: mode.value === 'epoch' ? epoch.value : null,
        direction: direction.value,
      })
      if (request === generation) ranked.value = rows
    } catch (e) {
      if (request === generation) rankError.value = errorText(e)
    } finally {
      if (request === generation) ranking.value = false
    }
  }

  return {
    ...selection,
    metric,
    mode,
    direction,
    epoch,
    records,
    error,
    ranked,
    metrics,
    fields,
    ready,
    ranking,
    rankError,
    canRank,
    rank,
    ...useRunDrafts(key, records),
  }
}
