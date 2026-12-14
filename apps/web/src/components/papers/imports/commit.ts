import { errorText } from '../../../api/http'
import { libraryApi } from '../../../api/library'
import type { Folder } from '../../../types/library'
import type { Pair } from './pairing'
import type { Batch, Bibliography } from './preview'
import type { Target } from './targets'

export type Decision = Target | 'new' | 'skip' | ''
export type Selection = Record<string, Decision>
export type Destination = { project?: number; folder?: number; tags: number[]; folders: Folder[] }
export type Saved = {
  imported: number
  duplicates: number
  attached?: number
  paper_ids?: number[]
}

export function decision(pair: Pair, selected: Selection): Decision {
  return (
    selected[pair.pdf.sha256] ??
    (pair.selected === 'new'
      ? 'new'
      : (pair.hits.find((hit) => hit.target.key === pair.selected)?.target ?? ''))
  )
}

function bibliographyOptions(book: Bibliography, entries: Target[]) {
  if (!book.sha256) return
  const targets: Record<number, number> = {}
  for (const { entry, record } of entries) {
    if (entry?.book === book.index && record.id && !book.entries?.[entry.index].id) {
      targets[entry.index] = record.id
    }
  }
  return { expected_sha256: book.sha256, targets: JSON.stringify(targets) }
}

async function folderFor(file: File, destination: Destination) {
  const names = file.webkitRelativePath.split('/').slice(0, -1)
  let folder = destination.folder
  for (const name of names) {
    const parent_id = folder ?? null
    let match = destination.folders.find((f) => f.name === name && f.parent_id === parent_id)
    if (!match) {
      match = await libraryApi.folder({ name, parent_id })
      destination.folders.push(match)
    }
    folder = match.id
  }
  return folder
}

export async function commit(
  batch: Batch,
  entries: Target[],
  pairs: Pair[],
  selected: Selection,
  destination: Destination,
  saved: Map<number, Saved>,
  progress: (text: string) => void,
) {
  const errors: string[] = []
  const { project, tags } = destination
  let done = 0
  let skipped = 0
  const total = batch.books.length + batch.pdfs.length
  function step() {
    progress('正在导入 ' + ++done + ' / ' + total)
  }
  for (const book of batch.books) {
    step()
    if (saved.has(book.index)) continue
    try {
      const folder = await folderFor(book.file, destination)
      const result = await libraryApi.bibliography(
        book.file,
        project,
        folder,
        tags,
        bibliographyOptions(book, entries),
      )
      saved.set(book.index, result)
    } catch (error) {
      errors.push(book.file.name + ' · ' + errorText(error))
    }
  }
  // Resolve the original entry index only after the corresponding bibliography succeeds.
  for (const pair of pairs) {
    const choice = decision(pair, selected)
    if (!choice || choice === 'skip') {
      skipped += pair.copies.length
      done += pair.copies.length
      continue
    }
    for (const pdf of pair.copies) {
      step()
      if (saved.has(pdf.index)) continue
      try {
        let paper_id: number | undefined
        if (choice !== 'new') {
          const entry = choice.entry
          const id = entry ? saved.get(entry.book)?.paper_ids?.[entry.index] : choice.record.id
          if (!id) throw new Error('对应书目尚未导入，已保留这份 PDF 等待重试')
          paper_id = id
        }
        const folder = await folderFor(pdf.file, destination)
        const record = await libraryApi.file(pdf.file, project, folder, tags, {
          paper_id,
          expected_sha256: pdf.sha256,
        })
        const added = !record.duplicate
        saved.set(pdf.index, {
          imported: Number(!paper_id && added),
          attached: Number(Boolean(paper_id) && added),
          duplicates: Number(!added),
        })
      } catch (error) {
        errors.push(pdf.file.name + ' · ' + errorText(error))
      }
    }
  }
  let added = 0,
    duplicates = 0,
    attached = 0
  for (const result of saved.values()) {
    added += result.imported
    duplicates += result.duplicates
    attached += result.attached ?? 0
  }
  const parts = ['新增 ' + added + ' 篇', '重复 ' + duplicates + ' 项']
  if (attached) parts.push('配入 ' + attached + ' 份 PDF')
  if (skipped) parts.push('跳过 ' + skipped + ' 个文件')
  return { summary: parts.join('，'), errors }
}
