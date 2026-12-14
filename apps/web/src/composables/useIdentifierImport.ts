import { ref } from 'vue'
import { libraryApi } from '../api/library'
import { errorText } from '../api/http'
import { useCatalog } from '../stores/catalog'

export function useIdentifierImport() {
  const db = useCatalog()
  const identifiers = ref('')
  const summary = ref('')
  const failed = ref<string[]>([])
  const running = ref(false)
  let stop = false
  function cancel() {
    stop = true
  }

  async function importIds(project?: number, folder?: number) {
    const ids = Array.from(
      new Set(
        identifiers.value
          .split(/\r?\n/)
          .map((i) => i.trim())
          .filter(Boolean),
      ),
    )
    if (!ids.length) throw new Error('请填写 DOI 或 arXiv 编号。')
    running.value = true
    stop = false
    failed.value = []
    let added = 0
    let duplicates = 0
    const pending = []
    try {
      for (const [index, id] of ids.entries()) {
        if (index) await new Promise((resolve) => window.setTimeout(resolve, 3100))
        if (stop) {
          pending.push(...ids.slice(index))
          break
        }
        summary.value = '正在检索 ' + (index + 1) + ' / ' + ids.length
        try {
          const match = await libraryApi.lookup(id)
          const result = await libraryApi.paper({
            ...match,
            project_ids: project ? [project] : [],
            folder_ids: folder ? [folder] : [],
          })
          if ('duplicate' in result && result.duplicate) duplicates++
          else added++
        } catch (e) {
          failed.value.push(id + ' · ' + errorText(e))
          pending.push(id)
        }
      }
      identifiers.value = pending.join('\n')
      summary.value = '新增 ' + added + ' 篇，重复 ' + duplicates + ' 篇'
      await db.reload()
      if (pending.length)
        throw new Error('还有 ' + pending.length + ' 个编号未导入，可继续处理剩余条目。')
      return summary.value
    } finally {
      running.value = false
    }
  }
  return { identifiers, summary, failed, running, cancel, importIds }
}
