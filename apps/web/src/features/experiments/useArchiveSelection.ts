import { computed, ref, watch, type Ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { Run } from '../../types/experiment'
import type { Metadata } from './useRunDrafts'

export function useArchiveSelection(
  props: { runs: Run[] },
  records: Ref<Record<number, Metadata>>,
  ready: Ref<boolean>,
) {
  const route = useRoute()
  const router = useRouter()
  const ids = ref<number[]>([])
  const key = ref<number>()
  const missingRun = ref(false)
  const showArchived = ref(false)
  const archived = (id: number) => !!records.value[id]?.archived
  const visible = computed(() =>
    ready.value ? props.runs.filter((run) => archived(run.id) === showArchived.value) : [],
  )

  function choose(id?: number) {
    missingRun.value = false
    key.value = id
    if (route.name === 'archive' && route.query.run !== undefined && route.query.run !== String(id))
      void router.replace({ query: { ...route.query, run: id } })
  }

  function archive() {
    showArchived.value = !showArchived.value
    ids.value = []
    choose(visible.value[0]?.id)
  }

  // Resolve a linked run only after its metadata has identified the correct archive tab.
  watch(
    [ready, () => route.query.run],
    ([loaded, target], [wasReady]) => {
      if (!loaded || route.name !== 'archive') return
      const run = props.runs.find((row) => String(row.id) === target)
      missingRun.value = target !== undefined && !run
      if (missingRun.value) {
        showArchived.value = false
        key.value = undefined
        ids.value = []
        return
      }
      const switched = !!run && archived(run.id) !== showArchived.value
      if (run) showArchived.value = archived(run.id)
      key.value = run?.id ?? visible.value[0]?.id
      if (!wasReady || switched) {
        const rows = visible.value.slice(0, 8).map((row) => row.id)
        if (run && !rows.includes(run.id)) rows[rows.length - 1] = run.id
        ids.value = rows
      }
    },
    { flush: 'sync' },
  )

  watch(visible, (runs) => {
    if (!ready.value || missingRun.value) return
    const shown = new Set(runs.map((r) => r.id))
    if (key.value === undefined || !shown.has(key.value)) choose(runs[0]?.id)
    if (ids.value.some((id) => !shown.has(id))) ids.value = ids.value.filter((id) => shown.has(id))
  })

  return { ids, key, missingRun, showArchived, visible, choose, archive }
}
