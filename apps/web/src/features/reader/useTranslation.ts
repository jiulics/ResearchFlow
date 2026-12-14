import { ref, computed, watch } from 'vue'
import { useTranslationJob } from './useTranslationJob'
import { json, errorText } from '../../api/http'
import { download, send, defaultModel } from '../shared'
import type { Citation } from './passageNote'
import type { TranslationRow } from './correctionCache'
import { useCorrection } from './useCorrection'
export type ReaderContext = {
  visible: boolean
  paperId: number
  reference?: Citation
  projectIds: number[]
  base: string
  page: number
  pages: number
  selection: string
  title: string
}
export function useTranslation(props: ReaderContext) {
  const project = ref<number | null>(props.projectIds.length === 1 ? props.projectIds[0] : null)
  const cfg = ref(defaultModel()),
    language = ref(props.reference?.language || '中文'),
    rows = ref<TranslationRow[]>([])
  const result = ref(''),
    message = ref(''),
    format = ref('paired')
  const busy = ref(false)
  const current = computed(() =>
    rows.value.find((row) => row.page === props.page && row.language === language.value),
  )
  const key = computed(() => props.base + '/translations?language=' + language.value)
  const endpoint = computed(
    () => key.value + '&editing=true' + (project.value ? '&project_id=' + project.value : ''),
  )
  const ready = ref(false)
  let generation = 0
  async function load() {
    const url = endpoint.value
    const request = ++generation
    try {
      const data = await json<TranslationRow[]>(url)
      if (request === generation && endpoint.value === url) {
        rows.value = data
        ready.value = true
      }
    } catch (error) {
      if (request === generation && endpoint.value === url) throw error
    }
  }
  const { active, job, status, offline, track, control, poll } = useTranslationJob(key, load)
  const { draft, controls } = useCorrection(props.base, current, project, load)

  async function safe(fn: () => Promise<void>) {
    message.value = ''
    try {
      await fn()
    } catch (e) {
      message.value = errorText(e)
    }
  }
  function reload() {
    ready.value = false
    rows.value = []
    return safe(load)
  }
  watch(endpoint, reload, { immediate: true })
  watch(
    key,
    (url) =>
      safe(async () => {
        const settings = await json<ReturnType<typeof defaultModel>>('/model')
        if (key.value === url) cfg.value = settings
      }),
    { immediate: true },
  )
  watch(
    () => props.visible,
    (visible) => {
      if (visible && ready.value) void safe(load)
    },
  )
  let selectionVersion = 0
  watch(
    () => [props.selection, props.page, endpoint.value],
    () => {
      selectionVersion++
      result.value = ''
    },
  )
  function begin(mode: string) {
    return safe(async () => {
      if (
        (mode === 'page' || mode === 'paragraphs') &&
        current.value &&
        !confirm('重新翻译会替换本页译文，继续吗？')
      )
        return
      busy.value = true
      status.value = ''
      const selection = selectionVersion
      const owner = key.value
      try {
        const data = await send<{ id: string; translated: string }>(props.base + '/translate', {
          project_id: project.value,
          language: language.value,
          page: props.page,
          selection: mode === 'selection' ? props.selection : '',
          all_pages: mode === 'all',
          refresh: mode === 'page' || (mode === 'paragraphs' && !!current.value),
          paragraphs: mode === 'paragraphs',
        })
        if (data.id) track(owner, data.id)
        else if (selection === selectionVersion) result.value = data.translated
      } catch (error) {
        if (mode !== 'selection' || selection === selectionVersion) throw error
      } finally {
        busy.value = false
      }
    })
  }
  function exportFile() {
    return safe(() =>
      download(
        props.base + '/export?language=' + language.value + '&format=' + format.value,
        props.title +
          '-' +
          language.value +
          '.' +
          (format.value === 'paired' ? 'pdf' : format.value),
      ),
    )
  }
  return {
    project,
    cfg,
    language,
    rows,
    draft,
    result,
    message: computed(() => message.value || status.value),
    offline,
    poll,
    format,
    active,
    job,
    busy,
    current,
    begin,
    control,
    controls,
    ready,
    reload,
    exportFile,
  }
}
