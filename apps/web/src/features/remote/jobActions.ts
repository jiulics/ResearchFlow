import { ended } from './follow'
import { confirmCuda } from './launch/cuda'
import type { Action, Job, Stage } from './types'

export const canStop = (state: Stage) => !ended(state) && state !== 'unknown' && state !== 'missing'

export function confirmAction(target: string, job: Job, action: Action) {
  const label = job.name + ' · ' + job.id.slice(0, 8)
  if (action === 'detach') {
    if (job.state !== 'missing') return false
    return window.confirm(
      [
        '结束对 ' + target + ' 上训练「' + label + '」的本地跟踪？',
        '仅结束本地跟踪，不会停止远端进程，远端结果仍未知。再次训练须另行确认。',
      ].join('\n\n'),
    )
  }
  if (action === 'stop')
    return (
      canStop(job.state) && window.confirm('确认停止 ' + target + ' 上的训练「' + label + '」？')
    )
  if (action === 'retry') {
    if (!ended(job.state)) return false
    const summary = [
      '确认在 ' + target + ' 新目录中重试「' + label + '」？将复用上次的文件和参数。',
      '程序和参数 ' + JSON.stringify(job.argv),
      confirmCuda(job.context?.launch?.cuda_visible_devices ?? null, job.argv.slice(3)),
    ]
    if (job.state === 'detached')
      summary.unshift('原训练可能仍在运行。请先核对远端进程，避免重复训练。')
    return window.confirm(summary.join('\n\n'))
  }
  return true
}
