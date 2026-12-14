export type Project = {
  id: number
  name: string
  color: string
  description: string
  archived: boolean
  deleted_at: string | null
  tag_ids: number[]
  run_ids: number[]
  paper_ids: number[]
  created_at: string
  updated_at: string
}

export type Folder = { id: number; name: string; parent_id: number | null }
export type Tag = { id: number; name: string; color: string }
export type Attachment = {
  id: number
  filename: string
  sha256: string
  size: number
  content_type: string
}
export type Version = Omit<Attachment, 'content_type'> & { page_count: number; created_at: string }
export type Paper = {
  id: number
  title: string
  authors: string[]
  year: number | null
  journal: string
  doi: string
  url: string
  pdf_urls: string[]
  arxiv_id: string
  abstract: string
  notes: string
  merged_from?: number | null
  merged_into?: number | null
  favorite: boolean
  status: 'unread' | 'reading' | 'read'
  page: number
  page_count: number
  filename: string
  sha256: string
  version_id: number | null
  versions: Version[]
  project_ids: number[]
  folder_ids: number[]
  tag_ids: number[]
  run_ids: number[]
  attachments: Attachment[]
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export type Backup = { name: string; size: number; created_at: string }
export type CollectionKind = 'tags' | 'folders'
export type Citation = Pick<
  Paper,
  'title' | 'authors' | 'year' | 'arxiv_id' | 'doi' | 'url' | 'abstract' | 'journal'
>

export type LibraryFilters = {
  search: string
  order: string
  view: string
  project?: number
  folder?: number
  tag?: number
  tags?: number[]
  author?: string
  year_from?: number
  year_to?: number
  status?: Paper['status']
}
