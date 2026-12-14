import { errorText, json } from '../../../api/http'

export type Reference = {
  title: string
  doi: string
  arxiv_id: string
  year: number | null
  id: number | null
  trashed: boolean
  filenames: string[]
}

export type Book = { kind: 'bibliography'; sha256: string; entries: Reference[] }
export type Pdf = {
  kind: 'pdf'
  sha256: string
  title: string
  dois: string[]
  arxiv_ids: string[]
  owner_id: number | null
  candidates: Reference[]
}
type Preview = Book | Pdf
export type Source = { file: File; index: number }
export type Bibliography = Source & Partial<Book>
export type Attachment = Source & Pdf
export type Batch = { books: Bibliography[]; pdfs: Attachment[] }

export function emptyBatch(): Batch {
  return { books: [], pdfs: [] }
}

async function inspect(file: File, signal: AbortSignal) {
  const body = new FormData()
  body.append('file', file)
  return json<Preview>('/bibliography/preview', { method: 'POST', body, signal })
}

export async function scan(files: File[], signal: AbortSignal, progress: (done: number) => void) {
  const batch = emptyBatch()
  const errors: string[] = []
  const needsPreview = files.some((file) => /\.pdf$/i.test(file.name))
  let cursor = 0
  let done = 0
  async function worker() {
    while (cursor < files.length && !signal.aborted) {
      const index = cursor++
      const file = files[index]
      try {
        const result = needsPreview ? await inspect(file, signal) : undefined
        if (result?.kind === 'pdf') batch.pdfs.push({ file, index, ...result })
        else batch.books.push({ file, index, ...result })
      } catch (error) {
        errors.push(file.name + ' · ' + errorText(error))
      }
      if (!signal.aborted) progress(++done)
    }
  }
  // Only two local reads at once, with one request per file regardless of batch size.
  await Promise.all([worker(), worker()])
  batch.books.sort((a, b) => a.index - b.index)
  batch.pdfs.sort((a, b) => a.index - b.index)
  return { batch, errors }
}
