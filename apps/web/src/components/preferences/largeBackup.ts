import { json, request } from '../../api/http'
import { send, download } from '../../features/shared'
import type { Backup } from '../../types/library'
import type { Preview } from './backupImport'

export const large = 100 * 1024 ** 2
const route = '/backups/transfers'

export async function discard(id: string) {
  await request(route + '/' + id, { method: 'DELETE' }).catch(() => undefined)
}

export async function stage(
  file: File,
  signal: AbortSignal,
  notify: (percent: number) => void,
): Promise<Preview> {
  const { id, chunk_size } = await send<{ id: string; chunk_size: number }>(route, {
    size: file.size,
  })
  const path = route + '/' + id
  try {
    let offset = 0
    while (offset < file.size) {
      signal.throwIfAborted()
      const end = Math.min(file.size, offset + chunk_size)
      const chunk = file.slice(offset, end, 'application/octet-stream')
      const ack = await json<{ received: number }>(path + '/chunks?offset=' + offset, {
        method: 'PUT',
        body: chunk,
      })
      if (ack.received !== end) throw new Error('读取位置发生变化，请重新选择备份。')
      offset = end
      notify(Math.floor((100 * offset) / file.size))
    }
    signal.throwIfAborted()
    const stats = await json<Omit<Preview, 'ticket'>>(path + '/preview', { method: 'POST' })
    signal.throwIfAborted()
    return { ...stats, ticket: id, staged: true }
  } catch (error) {
    await discard(id)
    throw error
  }
}

export function applyStaged(preview: Preview) {
  return send<{ previous: Backup }>(route + '/' + preview.ticket + '/restore', {
    sha256: preview.sha256,
    confirmed: 'restore',
  })
}

type FilePicker = (options: { suggestedName: string }) => Promise<FileSystemFileHandle>

export async function saveBackup(entry: Backup) {
  const path = '/backups/' + encodeURIComponent(entry.name)
  const picker = (window as Window & { showSaveFilePicker?: FilePicker }).showSaveFilePicker
  if (entry.size <= large || !picker) return download(path, entry.name)
  try {
    const target = await picker.call(window, { suggestedName: entry.name })
    const response = await request(path)
    if (!response.body) throw new Error('未收到备份内容，请重新下载。')
    await response.body.pipeTo(await target.createWritable())
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') return
    throw error
  }
}
