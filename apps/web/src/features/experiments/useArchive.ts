import { ref, computed, watch } from 'vue'
import { errorText, json } from '../../api/http'
import type { Run, Source } from '../../types/experiment'
import { send } from '../shared'
type Meta = {
  group: string
  labels: string[]
  environment: string
  notes: string
  parameters: Record<string, unknown>
  code_version: string
  link_seed: number | null
  fold: number | null
  resampling_seed: number | null
  archived: boolean
}
type Ranked = { id: number; name: string; value: number | null; source: Source | null }
export function useArchive(props: { runs: Run[] }) {
  const ids = ref<number[]>([]),
    key = ref<number>(),
    metric = ref(''),
    mode = ref('best'),
    direction = ref('max'),
    epoch = ref(1)
  const records = ref<Record<number, Meta>>({}),
    draft = ref<Meta>(),
    error = ref(''),
    params = ref(''),
    tags = ref('')
  const showArchived = ref(false)
  const ranked = ref<Ranked[]>([])
  const visible = computed(() =>
    props.runs.filter((r) => !!records.value[r.id]?.archived === showArchived.value),
  )
  const endpoint = '/experiment-details'
  const metrics = computed(() => [
    ...new Set(props.runs.filter((r) => ids.value.includes(r.id)).flatMap((r) => r.metrics)),
  ])
  const fields = computed(() => [
    ...new Set(ids.value.flatMap((id) => Object.keys(records.value[id]?.parameters || {}))),
  ])
  async function init() {
    try {
      records.value = await json(endpoint)
      key.value = visible.value[0]?.id
      ids.value = visible.value.slice(0, 8).map((r) => r.id)
      metric.value = metrics.value[0] || ''
    } catch (e) {
      error.value = errorText(e)
    }
  }
  watch(() => props.runs, init, { immediate: true })
  watch([ids, mode, metric, epoch, direction], () => {
    ranked.value = []
    if (!metrics.value.includes(metric.value)) metric.value = metrics.value[0] || ''
  })
  watch([key, records], () => {
    if (!key.value) {
      draft.value = undefined
      return
    }
    const item = records.value[key.value] || {
      group: '',
      labels: [],
      notes: '',
      environment: '',
      code_version: '',
      parameters: {},
      archived: false,
    }
    draft.value = { ...item }
    params.value = JSON.stringify(item.parameters, null, 2)
    tags.value = item.labels.join(', ')
  })
  async function save() {
    try {
      const data = {
        ...draft.value,
        labels: tags.value
          .split(/[,，]/)
          .map((x) => x.trim())
          .filter(Boolean),
        parameters: JSON.parse(params.value),
      }
      const item = await send<Meta>(endpoint + '/' + key.value, data, 'PUT')
      records.value = { ...records.value, [key.value!]: item }
      error.value = '配置已保存'
    } catch (e) {
      error.value = errorText(e)
    }
  }
  async function rank() {
    try {
      error.value = ''
      ranked.value = await send(endpoint + '/ranking', {
        metric: metric.value,
        runs: ids.value,
        mode: mode.value,
        epoch: epoch.value,
        direction: direction.value,
      })
    } catch (e) {
      error.value = errorText(e)
    }
  }
  function archive() {
    showArchived.value = !showArchived.value
    key.value = visible.value[0]?.id
    ids.value = []
  }

  return {
    ids,
    key,
    metric,
    mode,
    direction,
    epoch,
    records,
    draft,
    error,
    params,
    tags,
    showArchived,
    ranked,
    visible,
    metrics,
    fields,
    save,
    rank,
    archive,
  }
}
