import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { HttpError, errorText, json } from '../../api/http'
import { tabStorage } from '../../api/workspaceMode'
import type { Rejection } from './review/pageReview'
import { send } from '../shared'

type Job = {
  id: string
  current: number
  total: number
  state: string
  message: string
  result?: { empty: number[]; preserved?: number; rejected?: Rejection[] }
}

function outcome(job: Job) {
  if (job.state === 'failed') return job.message
  if (job.state === 'cancelled') return '任务已取消'
  if (job.result?.preserved !== undefined) {
    const { preserved, rejected = [], empty } = job.result
    const done = job.current - preserved - rejected.length - empty.length
    return [
      '已补译 ' + done + ' 页',
      '保留 ' + preserved + ' 页',
      empty.length ? empty.length + ' 页待识别' : '',
      rejected.length ? rejected.length + ' 页请在全文核对中查看' : '',
    ]
      .filter(Boolean)
      .join(' · ')
  }
  if (job.result?.empty.length)
    return '扫描页需先识别文字，第 ' + job.result.empty.join('、') + ' 页'
  return '翻译完成'
}

export function useTranslationJob(key: Ref<string>, reload: () => Promise<void>) {
  const task = ref('')
  const job = ref<Job>()
  const status = ref('')
  const rejected = ref<Rejection[]>([])
  const offline = ref(false)
  const active = computed(() => !!task.value)
  let timer: number | undefined
  let generation = 0
  let disposed = false

  function stop() {
    generation++
    window.clearTimeout(timer)
    task.value = ''
    job.value = undefined
    offline.value = false
  }

  function finish(text: string) {
    if (tabStorage.getItem(key.value) === task.value) tabStorage.removeItem(key.value)
    stop()
    status.value = text
  }

  async function poll() {
    if (!task.value || disposed) return
    const run = ++generation
    offline.value = false
    status.value = ''
    try {
      const update = await json<Job>('/work/' + task.value)
      if (run !== generation) return
      const previous = job.value?.current
      job.value = update
      const done = ['done', 'failed', 'cancelled'].includes(update.state)
      if (previous !== update.current || done) await reload()
      if (run !== generation) return
      if (done) {
        rejected.value = [
          ...(update.result?.rejected ?? []),
          ...(update.result?.empty ?? []).map((page) => ({
            page,
            reason: '上次未提取到文字 · 识别或录入',
            scan: true,
          })),
        ]
        finish(outcome(update))
      } else timer = window.setTimeout(poll, 850)
    } catch (error) {
      if (run !== generation) return
      if (error instanceof HttpError && error.status === 404) {
        finish('任务已结束或服务已重启，已保存的译文仍可使用。')
        return
      }
      status.value = errorText(error)
      offline.value = true
    }
  }

  function attach(id: string) {
    stop()
    rejected.value = []
    status.value = ''
    task.value = id
    if (id) void poll()
  }

  function track(owner: string, id: string) {
    tabStorage.setItem(owner, id)
    if (owner === key.value && !disposed) attach(id)
  }

  async function control(action: string) {
    const id = task.value
    try {
      await send('/work/' + id + '/' + action, {})
    } catch (error) {
      if (task.value === id) status.value = errorText(error)
    }
  }

  watch(key, (url) => attach(tabStorage.getItem(url) ?? ''), { immediate: true })
  onBeforeUnmount(() => {
    disposed = true
    stop()
  })
  return { active, job, rejected, status, offline, track, control, poll }
}
