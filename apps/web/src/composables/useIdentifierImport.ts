import { computed, onScopeDispose, reactive, ref, shallowReactive } from 'vue'
import { libraryApi } from '../api/library'
import { errorText } from '../api/http'
import type { Citation } from '../types/library'
import { previewIdentifiers, type Identifier } from '../components/papers/imports/identifiers'

type Result = { phase: 'added' | 'existing' | 'failed' | 'active'; message: string }
type Destination = { project_ids: number[]; folder_ids: number[]; tag_ids: number[] }
const lookupInterval = 3100

export function useIdentifierImport(reload: () => Promise<void>) {
  const identifiers = ref('')
  const summary = ref('')
  const running = ref(false)
  const stopping = ref(false)
  const excluded = reactive(new Set<string>())
  const results = reactive(new Map<string, Result>())
  const metadata = shallowReactive(new Map<string, Citation>())
  const lines = computed(() => previewIdentifiers(identifiers.value))
  const available = computed(() =>
    lines.value.flatMap(({ item, duplicateOf }) => {
      if (!item || duplicateOf) return []
      const state = results.get(item.key)?.phase
      return state === 'added' || state === 'existing' ? [] : [item]
    }),
  )
  const selected = computed(() => available.value.filter(({ key }) => !excluded.has(key)))
  const action = computed(() => {
    const queue = selected.value
    if (queue.length && queue.every(({ key }) => metadata.has(key))) return '重试本地保存'
    if (queue.length && queue.every(({ key }) => results.get(key)?.phase === 'failed'))
      return '重试查询并导入'
    return '联网查询并导入'
  })
  let nextLookup = 0
  let wake: (() => void) | undefined

  function choose(key: string, enabled: boolean) {
    if (enabled) excluded.delete(key)
    else excluded.add(key)
  }
  function chooseAll() {
    const enable = selected.value.length !== available.value.length
    for (const item of available.value) choose(item.key, enable)
  }

  function cancel() {
    stopping.value = true
    wake?.()
  }
  onScopeDispose(cancel, true)

  async function waitForTurn() {
    const delay = nextLookup - Date.now()
    if (delay <= 0) return
    await new Promise<void>((resolve) => {
      const timer = setTimeout(resolve, delay)
      wake = () => {
        clearTimeout(timer)
        resolve()
      }
    })
    wake = undefined
  }

  async function save({ key, value }: Identifier, destination: Destination) {
    try {
      let match = metadata.get(key)
      if (!match) {
        results.set(key, { phase: 'active', message: '正在查询' })
        try {
          match = await libraryApi.lookup(value)
          metadata.set(key, match)
        } finally {
          nextLookup = Date.now() + lookupInterval
        }
      }
      results.set(key, { phase: 'active', message: '正在保存' })
      const paper = await libraryApi.paper({ ...match, ...destination })
      const duplicate = 'duplicate' in paper && paper.duplicate
      results.set(key, {
        phase: duplicate ? 'existing' : 'added',
        message: paper.deleted_at ? '回收站已有' : duplicate ? '库内已有' : '已保存',
      })
      metadata.delete(key)
    } catch (error) {
      const reason = metadata.has(key) ? '保存失败，重试时沿用书目' : '查询失败'
      results.set(key, { phase: 'failed', message: reason + ' · ' + errorText(error) })
    }
  }

  async function importIds(project?: number, folder?: number, tags: number[] = []) {
    const queue = selected.value
    if (!queue.length) throw new Error('请填写编号并勾选至少一条有效记录。')
    const destination = {
      project_ids: project ? [project] : [],
      folder_ids: folder ? [folder] : [],
      tag_ids: [...tags],
    }
    running.value = true
    stopping.value = false
    try {
      for (const [index, item] of queue.entries()) {
        if (stopping.value) break
        summary.value = '正在处理 ' + (index + 1) + ' / ' + queue.length
        if (!metadata.has(item.key)) await waitForTurn()
        if (stopping.value) break
        await save(item, destination)
      }
      const all = [...results.values()]
      const added = all.filter((item) => item.phase === 'added').length
      const existing = all.filter((item) => item.phase === 'existing').length
      summary.value = '新增 ' + added + ' 篇，重复 ' + existing + ' 篇'
      const invalid = lines.value.filter((line) => line.issue).length
      if (invalid) summary.value += '，跳过无效编号 ' + invalid + ' 项'
      await reload()
      const remaining = selected.value.length
      if (remaining) throw new Error('还有 ' + remaining + ' 项未完成，可继续处理勾选项。')
      return summary.value
    } finally {
      running.value = false
      stopping.value = false
    }
  }
  return {
    identifiers,
    lines,
    selected,
    available,
    excluded,
    results,
    action,
    summary,
    running,
    stopping,
    choose,
    chooseAll,
    cancel,
    importIds,
  }
}
