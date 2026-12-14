import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { errorText } from '../../../api/http'
import { send } from '../../shared'
import { ended, manualOnly } from '../follow'
import { progress, remember } from '../progress'
import { observe } from '../reminders/session'
import type { Job } from '../types'
import { merge, type Curve, type Sample } from './curve'

export function useCurve(base: string, changed: (job: Job) => void, singleRead: () => boolean) {
  const path = ref(progress(base)?.csvPath ?? 'results.csv')
  const tracking = ref(false)
  const busy = ref(false)
  const warning = ref('')
  const failure = ref('')
  const view = shallowRef<Curve>()
  const hasValues = computed(() =>
    view.value?.csv.rows.some((row) => Object.values(row.values).some((value) => value !== null)),
  )
  let timer: number | undefined
  let disposed = false
  let failures = 0

  function pause() {
    tracking.value = false
    window.clearTimeout(timer)
  }

  function schedule(delay: number) {
    if (!tracking.value || disposed) return
    timer = window.setTimeout(() => {
      if (document.hidden) schedule(2000)
      else void refresh()
    }, delay)
  }

  function reset() {
    pause()
    failures = 0
    view.value = undefined
    warning.value = failure.value = ''
  }

  async function refresh() {
    if (busy.value || disposed) return
    window.clearTimeout(timer)
    warning.value = failure.value = ''
    busy.value = true
    let delay = 10000
    try {
      const result = await observe(base, () =>
        send<Sample>(base + '/metrics', {
          path: path.value,
          ...view.value?.checkpoint,
        }),
      )
      if (disposed) return
      changed(result.job)
      if (manualOnly(result.job.state)) pause()
      failures = 0
      if (result.status !== 'ok') {
        warning.value =
          result.status === 'missing'
            ? '尚未找到指标文件，请核对相对路径。'
            : '写入期间文件发生变化，稍后可再次读取。'
        if (result.status === 'missing' && ended(result.job.state)) pause()
        return
      }
      try {
        const next = await merge(view.value, result)
        if (disposed) return
        remember(base, { csvPath: path.value })
        view.value = next
        if (next.data.size < next.size) delay = 1000
        else if (ended(result.job.state)) pause()
      } catch (error) {
        pause()
        failure.value = errorText(error)
      }
    } catch (error) {
      delay = Math.min(60000, 10000 * 2 ** failures++)
      failure.value = errorText(error)
    } finally {
      busy.value = false
      schedule(delay)
    }
  }

  function start() {
    if (
      !/\.csv$/i.test(path.value) ||
      path.value.length > 512 ||
      path.value.split('/').some((item) => !/^[A-Za-z0-9_][A-Za-z0-9_.-]{0,150}$/.test(item))
    ) {
      failure.value = '请填写任务目录内的 CSV 相对路径，例如 runs/detect/train/results.csv'
      return
    }
    tracking.value = !singleRead()
    void refresh()
  }

  watch(singleRead, (manual) => {
    if (manual) pause()
  })
  watch(path, reset, { flush: 'sync' })
  onBeforeUnmount(() => {
    disposed = true
    pause()
  })
  return { path, busy, tracking, view, warning, failure, hasValues, start, pause, refresh }
}
