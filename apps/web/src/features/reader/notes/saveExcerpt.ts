import { json } from '../../../api/http'
import type { Paper } from '../../../types/library'
import { localImage, upload } from '../../knowledge/media'
import { blank } from '../../knowledge/types'
import { send } from '../../shared'

type Excerpt = {
  id: number
  title: string
  version: number
  page: number
  project: number | null
  image?: Blob
  text: string
}

// Keep source and destination tied to the click even if the image takes time to upload.
export async function saveExcerpt({ id, title, version, page, project, image, text }: Excerpt) {
  const label = title.slice(0, 450) + ' · PDF #' + version + ' · 第 ' + page + ' 页'
  const body = image ? localImage(label, await upload(image)) : '> ' + text.replaceAll('\n', '\n> ')
  if (project !== null) {
    const current = await json<Paper>('/papers/' + id)
    if (!current.project_ids.includes(project)) {
      throw new Error('这篇论文已移出所选项目。请重新打开论文后选择笔记项目。')
    }
  }
  const path = '/reader/' + id + '?version=' + version + '&page=' + page
  return send<{ id: number }>('/documents', {
    ...blank('note'),
    title: label,
    body,
    papers: [id],
    project_id: project,
    evidence: [{ kind: 'paper', id, path, label, text: image ? '论文截图' : text }],
  })
}
