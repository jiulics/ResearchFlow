import { tabStorage } from '../../api/workspaceMode'
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { json, errorText } from '../../api/http'
import { download, send, defaultModel } from '../shared'
import type { Citation } from './passageNote'
import type { TranslationRow } from './correctionCache'
import { useCorrection } from './useCorrection'
type Job = {
  id: string
  current: number
  total: number
  state: string
  message: string
  result?: { empty: number[] }
}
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
  const active = ref(false),
    job = ref<Job>(),
    busy = ref(false)
  const current = computed(() =>
    rows.value.find((row) => row.page === props.page && row.language === language.value),
  )
  const key = computed(() => props.base + '/translations?language=' + language.value)
  const endpoint = computed(
    () => key.value + '&editing=true' + (project.value ? '&project_id=' + project.value : ''),
  )
  let timer: number | undefined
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
  const { draft, controls } = useCorrection(props.base, current, project, load)

  async function safe(fn: () => Promise<void>) {
    message.value = ''
    try {
      await fn()
    } catch (e) {
      message.value = errorText(e)
      active.value = false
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
        cfg.value = await json('/model')
        if (key.value !== url) return
        const pending = tabStorage.getItem(url)
        if (pending) await poll(pending)
      }),
    { immediate: true },
  )
  watch(
    () => props.visible,
    (visible) => {
      if (visible && rows.value.length) void safe(load)
    },
  )
  watch(
    () => [props.selection, props.page, language.value],
    () => {
      result.value = ''
    },
  )
  onBeforeUnmount(() => clearTimeout(timer))
  async function poll(id: string) {
    const last = job.value?.current
    job.value = await json<Job>('/work/' + id)
    const j = job.value
    active.value = !['done', 'failed', 'cancelled'].includes(j.state)
    if (last !== j.current || !active.value) await load()
    if (active.value) timer = window.setTimeout(() => safe(() => poll(id)), 850)
    else {
      tabStorage.removeItem(key.value)
      message.value =
        j.state === 'failed'
          ? j.message
          : j.state === 'cancelled'
            ? '任务已取消'
            : j.result?.empty.length
              ? '扫描页需先识别文字，第 ' + j.result.empty.join('、') + ' 页'
              : '翻译完成'
    }
  }
  function begin(mode: string) {
    return safe(async () => {
      if (
        (mode === 'page' || mode === 'paragraphs') &&
        current.value &&
        !confirm('重新翻译会替换本页译文，继续吗？')
      )
        return
      busy.value = true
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
        if (data.id) {
          tabStorage.setItem(key.value, data.id)
          await poll(data.id)
        } else result.value = data.translated
      } finally {
        busy.value = false
      }
    })
  }
  function control(action: string) {
    return safe(async () => {
      await send('/work/' + job.value!.id + '/' + action, {})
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
    message,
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
