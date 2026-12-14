import { computed, onBeforeUnmount, ref, shallowRef, watch, type Ref } from 'vue'
import { send } from '../../shared'
import type { Sample } from '../types'

export type SampleSource = 'history' | 'current' | 'interrupted'
type Execute = (action: () => Promise<void>) => Promise<void>

export function useSampling(base: Ref<string>, execute: Execute) {
  const history = shallowRef<Sample[]>([])
  const data = computed(() => history.value.at(-1))
  const automatic = ref(false)
  const source = ref<SampleSource>('history')
  let timer: number | undefined

  function sample() {
    return execute(async () => {
      try {
        const latest = await send<Sample>(base.value + '/sample', {})
        history.value = [...history.value.slice(-239), latest]
        source.value = 'current'
      } catch (error) {
        source.value = 'interrupted'
        throw error
      }
    })
  }
  function reset() {
    automatic.value = false
    history.value = []
    source.value = 'history'
  }
  watch(automatic, (on) => {
    window.clearInterval(timer)
    if (on) {
      void sample()
      timer = window.setInterval(() => {
        if (!document.hidden) void sample()
      }, 30000)
    }
  })
  onBeforeUnmount(() => window.clearInterval(timer))
  return { history, data, automatic, sample, source, reset }
}
