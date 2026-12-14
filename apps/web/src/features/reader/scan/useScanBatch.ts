import type { PDFDocumentProxy } from 'pdfjs-dist'
import { computed, onBeforeUnmount, ref } from 'vue'
import { errorText, HttpError, json } from '../../../api/http'
import { send } from '../../shared'
import { createScanner } from './engine'

export type Scope = {
  doc: PDFDocumentProxy
  base: string
  scanning: boolean
  setRunning: (active: boolean) => void
  blocked: (page: number) => boolean
  updated: (page: number) => void
}
type Page = { body: string; ocr: number; revision: string }
type State = 'idle' | 'running' | 'pausing' | 'paused' | 'done'
type Notice = { page: number; message: string }

async function hasText(doc: PDFDocumentProxy, page: number) {
  const sheet = await doc.getPage(page)
  const { items } = await sheet.getTextContent()
  return items.some((item) => 'str' in item && item.str.trim())
}

export function useScanBatch(scope: Scope) {
  const start = ref(1)
  const end = ref(scope.doc.numPages)
  const next = ref(1)
  const state = ref<State>('idle')
  const progress = ref('')
  const problem = ref('')
  const saved = ref(0)
  const skipped = ref(0)
  const notices = ref<Notice[]>([])
  const total = computed(() => end.value - start.value + 1)
  const valid = computed(
    () =>
      Number.isInteger(start.value) &&
      Number.isInteger(end.value) &&
      start.value >= 1 &&
      end.value <= scope.doc.numPages &&
      total.value > 0,
  )
  const running = computed(() => state.value === 'running' || state.value === 'pausing')
  let disposed = false
  onBeforeUnmount(() => {
    disposed = true
    scope.setRunning(false)
  })

  function notice(page: number, message: string) {
    notices.value.push({ page, message })
  }

  function clear() {
    state.value = 'idle'
    notices.value = []
    problem.value = progress.value = ''
    saved.value = skipped.value = 0
    next.value = start.value
  }

  async function run() {
    if (running.value || !valid.value || scope.scanning) return
    if (state.value !== 'paused') clear()
    state.value = 'running'
    scope.setRunning(true)
    problem.value = ''
    let scanner: Awaited<ReturnType<typeof createScanner>> | undefined
    async function processPage(page: number) {
      const path = scope.base + '/pages/' + page
      if (scope.blocked(page)) return notice(page, '正在校订或单页识别')
      if (await hasText(scope.doc, page)) return skipped.value++
      if (disposed) return
      const current = await json<Page>(path + '?editing=true')
      if (current.body.trim() || current.ocr) return skipped.value++
      if (disposed) return
      scanner ??= await createScanner((value) => {
        progress.value = value
      })
      if (disposed) return
      const body = await scanner.read(scope.doc, page)
      if (disposed) return
      if (!body) return notice(page, '未识别到文字')
      if (scope.blocked(page)) return notice(page, '已保留当前校订')
      await send(path, { body, expected_revision: current.revision }, 'PUT')
      saved.value++
      if (!disposed) scope.updated(page)
    }
    try {
      while (!disposed && next.value <= end.value && state.value === 'running') {
        progress.value = '检查文字层…'
        try {
          await processPage(next.value)
        } catch (error) {
          if (error instanceof HttpError && error.status === 409)
            notice(next.value, '已保留其他窗口的修改')
          else if (error instanceof HttpError && error.status === 422)
            notice(next.value, '请单独检查此页')
          else throw error
        }
        next.value++
      }
    } catch (error) {
      problem.value = errorText(error)
    } finally {
      await scanner?.close()
      if (!disposed) {
        state.value = next.value > end.value ? 'done' : 'paused'
        scope.setRunning(false)
      }
    }
  }
  return {
    start,
    end,
    next,
    state,
    progress,
    problem,
    saved,
    skipped,
    notices,
    total,
    valid,
    running,
    run,
    clear,
  }
}
