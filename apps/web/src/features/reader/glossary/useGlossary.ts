import { computed, onBeforeUnmount, reactive, ref, watch, type Ref } from 'vue'
import { errorText, HttpError, json } from '../../../api/http'
import { libraryApi } from '../../../api/library'
import type { Project } from '../../../types/library'
import { send } from '../../shared'
import { start, protect, persist, type Glossary, type Snapshot } from './cache'
import type { TermForm } from './quickTerm'
import type { ImportPreview } from './terms'

export const conflict = (item: Glossary) =>
  !!item.saved && !!item.draft && item.draft.revision !== item.saved.revision
export const original = (item: Glossary) => item.draft?.body ?? item.saved?.body ?? ''

export function edit(item: Glossary, body: string) {
  if (!item.saved || conflict(item) || item.blocked || item.pending) return
  item.draft =
    body === item.saved.body && !item.preview ? undefined : { body, revision: item.saved.revision }
  item.message = item.error = ''
  persist(item)
}

export function quick(item: Glossary, value?: TermForm) {
  item.quick = value
}

export function acceptTerm(item: Glossary, body: string, update: boolean) {
  edit(item, body)
  item.quick = undefined
  item.message = item.draft
    ? '已' + (update ? '更新' : '加入') + '草稿，点击「保存项目术语」后生效。'
    : '当前草稿与已保存的术语相同。'
}

export function preview(item: Glossary, value?: ImportPreview) {
  item.preview = value
  edit(item, original(item))
  if (item.blocked || conflict(item)) persist(item)
}

export function resolve(item: Glossary, keep: boolean) {
  if (!item.saved || item.pending) return
  if (!keep && !confirm('丢弃当前项目的本地修改及导入预览，使用最新保存的术语？')) return
  const body = keep ? original(item) : item.saved.body
  if (!keep) item.preview = undefined
  item.draft = undefined
  edit(item, body)
}

export function useGlossary(
  ids: () => number[],
  project: Ref<number | null>,
  paperId: () => number,
  saved: () => void,
) {
  const entries = reactive(new Map<number, Glossary>())
  const available = ref<Project[]>([])
  const error = ref('')
  const options = computed(() => available.value.filter((p) => ids().includes(p.id)))
  const selected = computed(() => options.value.find((p) => p.id === project.value))
  const active = computed(() => selected.value && entries.get(selected.value.id))
  let mounted = true
  const attached = (item: Glossary) => mounted && entries.get(item.id) === item
  onBeforeUnmount(() => {
    mounted = false
  })
  protect(entries)

  async function projects() {
    error.value = ''
    try {
      available.value = await libraryApi.projects()
    } catch (e) {
      error.value = errorText(e)
    }
  }

  async function load(item: Glossary) {
    if (item.pending === 'save') return
    const ticket = ++item.ticket
    item.pending = 'load'
    item.error = item.message = ''
    try {
      const data = await json<Snapshot>(
        '/glossaries/' + item.id + '?editing=true&paper_id=' + paperId(),
      )
      if (!attached(item) || ticket !== item.ticket) return
      item.saved = data
      item.blocked = false
      if (item.draft?.body === data.body && !item.preview) {
        item.draft = undefined
        persist(item)
      }
      if (item.draft) item.message = '已恢复本项目草稿'
    } catch (e) {
      if (ticket !== item.ticket) return
      item.blocked = true
      item.error = errorText(e)
    } finally {
      if (ticket === item.ticket) item.pending = ''
    }
  }

  watch([selected, paperId], ([value, paper], [, previous]) => {
    if (paper !== previous) entries.clear()
    if (!value) return
    if (!entries.has(value.id)) entries.set(value.id, start(value))
    void load(entries.get(value.id)!)
  })
  void projects()

  async function save(item: Glossary) {
    if (
      !attached(item) ||
      active.value !== item ||
      !item.saved ||
      !item.draft ||
      item.pending ||
      item.blocked ||
      item.preview ||
      conflict(item)
    )
      return
    item.pending = 'save'
    item.error = item.message = ''
    try {
      const data = await send<Snapshot>(
        '/glossaries/' + item.id,
        {
          body: item.draft.body,
          expected_revision: item.saved.revision,
          paper_id: paperId(),
        },
        'PUT',
      )
      if (!attached(item)) return
      item.saved = data
      item.draft = undefined
      persist(item)
      item.message = '项目术语已保存'
      if (active.value === item) saved()
    } catch (e) {
      if (!attached(item)) return
      if (e instanceof HttpError && e.status === 409) {
        item.pending = ''
        await load(item)
      } else {
        item.error = errorText(e)
        if (e instanceof HttpError && [404, 422].includes(e.status)) item.blocked = true
      }
    } finally {
      if (item.pending === 'save') item.pending = ''
    }
  }
  return { options, selected, active, entries, error, projects, load, save }
}
