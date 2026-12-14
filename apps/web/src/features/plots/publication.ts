import { computed, onMounted, ref, shallowRef, type Ref } from 'vue'
import { errorText, json, request } from '../../api/http'
import { send } from '../shared'
import type { Style } from './models'

const endpoint = '/plots/styles'
const visualFields = [
  'width',
  'height',
  'font_family',
  'font_size',
  'line_width',
  'grid',
  'markers',
  'legend',
  'dpi',
  'palette',
] as const

type Appearance = Pick<Style, (typeof visualFields)[number]>
type Preset = { id: number; name: string; appearance: Appearance; updated_at: string }
type Action = 'create' | 'rename' | 'replace'

export const familyNames = { auto: '自动搭配', sans: '无衬线', serif: '衬线' }

// Keep labels, figure kind, grouping, smoothing and statistics out of both save and apply.
export function appearance(style: Appearance): Appearance {
  const fields = visualFields.map((key) => [key, style[key]])
  return { ...Object.fromEntries(fields), palette: [...style.palette] } as Appearance
}

export function usePublication(style: Ref<Style>) {
  const presets = shallowRef<Preset[]>([])
  const current = ref(0)
  const selected = computed(() => presets.value.find((entry) => entry.id === current.value))
  const name = ref('')
  const status = ref('')
  const failure = ref('')
  const busy = ref(false)
  const changed = computed(() => !!name.value && name.value !== selected.value?.name)

  function choose(id: number) {
    current.value = id
    name.value = selected.value?.name ?? ''
    failure.value = status.value = ''
  }

  async function perform(action: () => Promise<void>) {
    busy.value = true
    failure.value = status.value = ''
    try {
      await action()
    } catch (e) {
      failure.value = errorText(e)
    } finally {
      busy.value = false
    }
  }

  function load() {
    return perform(async () => {
      presets.value = await json<Preset[]>(endpoint)
      choose(presets.value[0]?.id ?? 0)
    })
  }

  function apply() {
    const entry = selected.value
    if (!entry) return
    Object.assign(style.value, appearance(entry.appearance))
    failure.value = ''
    status.value = '已应用「' + entry.name + '」，数据和统计设置保持原样。'
  }

  function persist(label: string, settings: Appearance, id?: number) {
    return perform(async () => {
      const body = { name: label, appearance: appearance(settings) }
      const saved = id
        ? await send<Preset>(endpoint + '/' + id, body, 'PUT')
        : await send<Preset>(endpoint, body)
      presets.value = [saved, ...presets.value.filter((p) => p.id !== saved.id)]
      choose(saved.id)
      status.value = '已保存「' + saved.name + '」。'
    })
  }

  function write(mode: Action) {
    if (mode === 'create') return persist(name.value, style.value)
    const entry = selected.value
    if (!entry) return
    if (mode === 'rename') return persist(name.value, entry.appearance, entry.id)
    if (window.confirm('用当前图表的外观更新「' + entry.name + '」？'))
      return persist(entry.name, style.value, entry.id)
  }

  function remove() {
    const entry = selected.value
    if (!entry || !window.confirm('删除样式「' + entry.name + '」？已保存的图表版本会保留。'))
      return
    return perform(async () => {
      await request(endpoint + '/' + entry.id, { method: 'DELETE' })
      presets.value = presets.value.filter((p) => p.id !== entry.id)
      choose(presets.value[0]?.id ?? 0)
      status.value = '已删除「' + entry.name + '」。'
    })
  }

  onMounted(load)
  return {
    presets,
    current,
    selected,
    name,
    busy,
    status,
    failure,
    changed,
    choose,
    apply,
    write,
    remove,
    load,
  }
}
