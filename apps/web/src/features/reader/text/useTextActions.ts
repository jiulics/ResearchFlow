import { onBeforeUnmount, ref } from 'vue'
import { errorText, HttpError } from '../../../api/http'
import { send } from '../../shared'
import { ocr } from '../pdf'
import {
  hasConflict,
  usePageText,
  type TextPage,
  type TextSource,
  type SavedPage,
} from './usePageText'

export function useTextActions(props: TextSource, changed: (page: number) => void) {
  const { page, pages, otherDrafts, blocked, load, edit, clear } = usePageText(props)
  const scanning = ref(0)
  let disposed = false
  onBeforeUnmount(() => {
    disposed = true
  })

  // Capture the originating page and revision. Neither may follow the reader during a pending write.
  async function write(item: TextPage, body: string | undefined, message: string, undo = false) {
    const original = item.saved
    if (!original || item.pending || hasConflict(item)) return
    const expected_revision = original.revision
    item.pending = 'save'
    item.status = '正在保存…'
    item.failure = ''
    try {
      const updated =
        body === undefined
          ? await send<SavedPage>(item.path + '/restore-text', { expected_revision })
          : await send<SavedPage>(item.path, { body, expected_revision }, 'PUT')
      if (disposed) return
      clear(item)
      item.undo = undo ? undefined : original
      item.saved = updated
      item.status = message
      changed(item.number)
    } catch (error) {
      if (disposed) return
      item.pending = ''
      item.status = ''
      if (error instanceof HttpError && error.status === 409) await load(item)
      item.failure = [errorText(error), item.failure].filter(Boolean).join(' ')
    } finally {
      item.pending = ''
    }
  }

  function save(item: TextPage) {
    const text = item.draft?.text.trim()
    if (text && Array.from(text).length <= 200000) return write(item, text, '本页文字已保存')
  }

  function restore(item: TextPage) {
    if (!item.saved?.ocr || item.editing) return
    if (
      !confirm(
        '恢复第 ' + item.number + ' 页的 PDF 文字层？现有校订会被替换，扫描页可能恢复为空白。',
      )
    )
      return
    return write(item, undefined, '已恢复 PDF 文字层')
  }

  function undo(item: TextPage) {
    if (
      !item.undo ||
      item.editing ||
      !confirm('撤销第 ' + item.number + ' 页上一次保存的文字修改？')
    )
      return
    return write(item, item.undo.ocr ? item.undo.body : undefined, '已撤销上次修改', true)
  }

  function discard(item: TextPage) {
    if (item.pending || (item.draft && !confirm('丢弃这页尚未保存的文字草稿？'))) return
    clear(item)
  }

  async function scan(item: TextPage) {
    if (!item.saved || scanning.value || item.pending || item.editing) return
    scanning.value = item.number
    item.pending = 'scan'
    item.status = '正在读取页面…'
    item.failure = ''
    try {
      const text = await ocr(props.doc, item.number, (msg) => {
        item.status = msg
      })
      if (disposed) return
      if (!text) throw new Error('没有识别到文字')
      if (text === item.saved.body) {
        item.status = '识别结果与本页文字相同'
        return
      }
      edit(item, text)
      if (item.saved.body || Array.from(text).length > 200000) {
        item.status = '已将识别结果放入草稿，核对后再保存。'
      } else {
        item.pending = ''
        await write(item, text, '本页 OCR 文字已保存')
      }
    } catch (error) {
      item.status = ''
      item.failure = errorText(error)
    } finally {
      item.pending = ''
      scanning.value = 0
    }
  }

  function updated(number: number) {
    const item = pages.get(number)
    if (item) void load(item)
    changed(number)
  }

  return {
    page,
    otherDrafts,
    scanning,
    blocked,
    updated,
    scan,
    save,
    undo,
    restore,
    edit,
    discard,
    load,
  }
}
