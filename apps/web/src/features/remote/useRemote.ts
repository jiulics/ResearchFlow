import { ref, computed, watch, nextTick, onScopeDispose } from 'vue'
import { useRoute } from 'vue-router'
import { json, request, errorText } from '../../api/http'
import { send } from '../shared'
import { current, follow, type LogView } from './follow'
import { clearReminders, jobPath, observe } from './reminders/session'
import { useReminders } from './reminders/useReminders'
import { useSampling } from './resources/useSampling'
import { saveLimits } from './resources/limits'
import { confirmAction } from './jobActions'
import { forgetProgress, progress, remember } from './progress'
import { endpoint, type Profile, type Job, type Sample, type Action } from './types'

export function useRemote() {
  const route = useRoute()
  let disposed = false
  onScopeDispose(() => {
    disposed = true
  })
  const focusedJob = ref('')
  const servers = ref<Profile[]>([])
  const selected = ref(0)
  const active = computed(() => servers.value.find((item) => item.id === selected.value))
  const jobs = ref<Job[]>([])
  useReminders(selected, jobs)
  const log = ref<LogView>()
  const busy = ref(false)
  const error = ref('')
  const creating = ref(false)
  const base = computed(() => '/servers/' + selected.value)
  const { history, data, automatic, sample, source, reset } = useSampling(base, execute)

  async function execute(fn: () => Promise<void>) {
    if (busy.value) return
    busy.value = true
    error.value = ''
    try {
      await fn()
    } catch (e) {
      error.value = errorText(e)
    } finally {
      busy.value = false
    }
  }
  async function select(id: number) {
    focusedJob.value = ''
    reset()
    log.value = undefined
    jobs.value = []
    selected.value = id
    if (id) {
      jobs.value = await json<Job[]>(base.value + '/jobs')
      history.value = await json<Sample[]>(base.value + '/samples')
    }
  }
  function save(profile: Omit<Profile, 'id'>) {
    return execute(async () => {
      const saved = await send<Profile>('/servers', profile)
      servers.value.push(saved)
      creating.value = false
      await select(saved.id)
    })
  }
  function forget() {
    if (
      !active.value ||
      !window.confirm('从本地移除 ' + endpoint(active.value) + ' 的连接配置？远端目录会保留。')
    )
      return
    return execute(async () => {
      await request(base.value, { method: 'DELETE' })
      clearReminders(selected.value)
      forgetProgress(selected.value)
      saveLimits(selected.value)
      servers.value = servers.value.filter((s) => s.id !== selected.value)
      await select(servers.value[0]?.id || 0)
    })
  }
  function submit(form: FormData) {
    return execute(async () => {
      try {
        await json<Job>(base.value + '/jobs', { method: 'POST', body: form })
      } finally {
        jobs.value = await json<Job[]>(base.value + '/jobs')
      }
    })
  }
  function act(job: Job, action: Action) {
    if (busy.value || !active.value || !confirmAction(endpoint(active.value), job, action)) return
    return execute(async () => {
      const path = jobPath(selected.value, job.id)
      if (action === 'log') {
        const previous = current(job.id, progress(path)?.log)
        try {
          const result = await observe(path, () => follow(path, previous))
          if (disposed) return
          remember(path, { log: result.view })
          log.value = result.view
          jobs.value = jobs.value.map((item) => (item.id === job.id ? result.job : item))
        } catch (e) {
          if (disposed) return
          log.value = { ...previous, waiting: true }
          jobs.value = await json<Job[]>(base.value + '/jobs')
          throw e
        }
      } else {
        try {
          const confirmed = action === 'detach' ? 'detach' : true
          const runAction = () => send<Job>(path + '/' + action, { confirmed })
          if (action === 'retry') await runAction()
          else await observe(path, runAction)
        } finally {
          jobs.value = await json<Job[]>(base.value + '/jobs')
        }
      }
    })
  }
  async function openLink(location: string) {
    const { server, job } = route.query
    creating.value = false
    const profiles = await json<Profile[]>('/servers')
    if (location !== route.fullPath) return
    servers.value = profiles
    const linked = profiles.find((s) => String(s.id) === server)
    await select(linked?.id || profiles[0]?.id || 0)
    if (location !== route.fullPath) return
    if (server && !linked) {
      error.value = '链接中的服务器配置已移除，请核对当前服务器。'
    } else if (linked && typeof job === 'string') {
      if (!jobs.value.some((item) => item.id === job)) {
        error.value = '此服务器没有对应的本地任务记录。'
        return
      }
      focusedJob.value = job
      await nextTick()
      const entry = document.getElementById('job-' + job)
      entry?.focus({ preventScroll: true })
      entry?.scrollIntoView({ block: 'center' })
    }
  }
  // A new search result can arrive during a pending action. Follow only the latest location.
  let opened: string | undefined
  watch(
    [() => route.fullPath, busy],
    ([location, working]) => {
      if (route.name !== 'servers' || opened === location) return
      automatic.value = false
      if (working) return
      opened = location
      void execute(() => openLink(location))
    },
    { immediate: true },
  )
  return {
    servers,
    selected,
    active,
    creating,
    data,
    source,
    history,
    jobs,
    focusedJob,
    log,
    busy,
    automatic,
    error,
    choose: (id: number) => execute(() => select(id)),
    save,
    forget,
    submit,
    act,
    sample,
  }
}
