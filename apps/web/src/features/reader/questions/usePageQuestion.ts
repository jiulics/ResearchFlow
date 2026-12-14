import { computed, ref, watch } from 'vue'
import { json, errorText } from '../../../api/http'
import { defaultModel, send, type Model } from '../../shared'
import type { Analysis } from '../../ai/types'
import type { Layout, Paragraph } from '../parallel'
import { fingerprint } from '../passageNote'

export type PageScope = {
  visible: boolean
  base: string
  paper: number
  version: number
  page: number
  selection: string
}

function compact(text: string) {
  return text.normalize('NFC').replace(/\s+/g, '')
}

export function usePageQuestion(props: PageScope) {
  const url = computed(() => props.base + '/paragraphs/' + props.page)
  const items = ref<Paragraph[]>([])
  const selected = ref<number[]>([])
  const words = computed(() =>
    selected.value.reduce((count, i) => count + items.value[i].original.length, 0),
  )
  const question = ref('')
  const loading = ref(false)
  const saving = ref(false)
  const failure = ref('')
  const hint = ref('')
  const model = ref(defaultModel())
  const result = ref<Analysis>()
  const reload = ref(0)
  let request = 0

  watch(url, () => {
    request++
    selected.value = []
    items.value = []
    result.value = undefined
    question.value = ''
    saving.value = false
    hint.value = ''
  })
  watch(
    [url, () => props.visible, reload],
    async ([path, visible], _, cleanup) => {
      if (!visible) return
      const controller = new AbortController()
      cleanup(() => controller.abort())
      const { signal } = controller
      loading.value = true
      failure.value = ''
      try {
        const [page, config] = await Promise.all([
          json<Layout>(path, { signal }),
          json<Model>('/model', { signal }),
        ])
        if (signal.aborted) return
        const changed = selected.value.some(
          (i) => items.value[i]?.original !== page.items[i]?.original,
        )
        if (changed) {
          selected.value = []
          hint.value = '原文已更新，请核对后重新勾选。'
        }
        items.value = page.items
        model.value = config
      } catch (e) {
        if (!signal.aborted) failure.value = errorText(e)
      } finally {
        if (!signal.aborted) loading.value = false
      }
    },
    { immediate: true },
  )

  watch([items, () => props.selection], ([blocks, quote]) => {
    if (!blocks.length || !quote || !props.visible || saving.value) return
    const text = compact(quote)
    const matches = blocks.flatMap((block, i) =>
      text && compact(block.original).includes(text) ? [i] : [],
    )
    if (matches.length === 1) {
      const index = matches[0]
      if (!selected.value.includes(index) && selected.value.length < 8) selected.value.push(index)
      hint.value = selected.value.includes(index) ? '已选中划词所在的完整段落。' : '最多可选 8 段。'
    } else {
      hint.value = '请在下方勾选对应的完整段落。'
    }
  })

  async function submit(generate: boolean) {
    const current = ++request
    const subject = question.value.trim() || '第 ' + props.page + ' 页原文摘录'
    const reading = { paper_id: props.paper, version_id: props.version, page: props.page }
    const snapshot = selected.value.map((index) => ({ index, text: items.value[index].original }))
    failure.value = ''
    saving.value = true
    try {
      const paragraphs = await Promise.all(
        snapshot.map(async ({ index, text }) => ({
          index: index + 1,
          digest: await fingerprint(text),
        })),
      )
      if (current !== request) return
      const answer = await send<Analysis>('/assistant', {
        question: subject,
        reading: { ...reading, paragraphs },
        generate,
      })
      if (current === request) result.value = answer
    } catch (e) {
      if (current === request) failure.value = errorText(e)
    } finally {
      if (current === request) saving.value = false
    }
  }

  return {
    items,
    selected,
    words,
    loading,
    saving,
    failure,
    hint,
    model,
    question,
    result,
    reload,
    submit,
  }
}
