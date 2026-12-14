import { computed, reactive, shallowReactive, watch, type Ref } from 'vue'
import { errorText } from '../../api/http'
import { send } from '../shared'

type NumericField = 'link_seed' | 'fold' | 'resampling_seed'
type Details = {
  group: string
  environment: string
  notes: string
  code_version: string
  archived: boolean
}
export type Metadata = Details &
  Record<NumericField, number | null> & {
    labels: string[]
    parameters: Record<string, unknown>
  }

export type RunFields = Details &
  Record<NumericField, number | '' | null> & {
    tags: string
    params: string
  }

function edit(record?: Metadata) {
  const fields = reactive<RunFields>({
    group: record?.group ?? '',
    environment: record?.environment ?? '',
    notes: record?.notes ?? '',
    code_version: record?.code_version ?? '',
    archived: record?.archived ?? false,
    link_seed: record?.link_seed ?? null,
    fold: record?.fold ?? null,
    resampling_seed: record?.resampling_seed ?? null,
    tags: record?.labels.join(', ') ?? '',
    params: JSON.stringify(record?.parameters ?? {}, null, 2),
  })
  const fingerprint = computed(() => JSON.stringify({ ...fields, ...numbers(fields) }))
  return reactive({
    fields,
    fingerprint,
    baseline: fingerprint.value,
    submitted: '',
    saving: false,
    receipt: '',
  })
}

function numbers({ link_seed, fold, resampling_seed }: RunFields) {
  return {
    link_seed: link_seed === '' ? null : link_seed,
    fold: fold === '' ? null : fold,
    resampling_seed: resampling_seed === '' ? null : resampling_seed,
  }
}

function metadata(fields: RunFields): Metadata {
  const { tags, params, ...details } = fields
  const parameters = JSON.parse(params)
  if (!parameters || typeof parameters !== 'object' || Array.isArray(parameters))
    throw new Error('超参数请填写 JSON 对象')
  return {
    ...details,
    ...numbers(fields),
    labels: tags
      .split(/[,，]/)
      .map((s) => s.trim())
      .filter(Boolean),
    parameters,
  }
}

export function useRunDrafts(key: Ref<number | undefined>, records: Ref<Record<number, Metadata>>) {
  // A pending request and unsaved inputs belong to one run, even when another one is open.
  const drafts = shallowReactive(new Map<number, ReturnType<typeof edit>>())
  watch(
    key,
    (id) => {
      if (id !== undefined && !drafts.has(id)) drafts.set(id, edit(records.value[id]))
    },
    { immediate: true, flush: 'sync' },
  )
  const editor = computed(() => (key.value === undefined ? undefined : drafts.get(key.value)))

  function dirty(id: number) {
    const state = drafts.get(id)
    return state && state.baseline !== state.fingerprint
  }

  const feedback = computed(() => {
    const state = editor.value
    if (!state) return ''
    const current = state.fingerprint
    if (state.saving)
      return current === state.submitted ? '正在保存配置…' : '正在保存上一份配置，当前修改尚未保存'
    if (current === state.submitted) return state.receipt
    return current === state.baseline ? '' : '当前修改尚未保存'
  })

  async function save() {
    const id = key.value
    const state = editor.value
    if (id === undefined || !state || state.saving) return
    state.saving = true
    state.submitted = state.fingerprint
    try {
      const body = metadata(state.fields)
      const item = await send<Metadata>('/experiment-details/' + id, body, 'PUT')
      records.value[id] = item
      state.baseline = state.submitted
      state.receipt = '配置已保存'
    } catch (error) {
      state.receipt = error instanceof SyntaxError ? '超参数 JSON 格式有误' : errorText(error)
    } finally {
      state.saving = false
    }
  }

  return { editor, feedback, dirty, save }
}
