import { json, request } from './http'
import type { Backup, Citation, Folder, Paper, Project, Tag } from '../types/library'

function save<T>(path: string, data: unknown, id?: number) {
  return json<T>(id ? `${path}/${id}` : path, {
    method: id ? 'PATCH' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
}
function upload<T>(
  path: string,
  file: File,
  project?: number,
  folder?: number,
  tags?: number[],
  fields?: Record<string, string | number | undefined>,
) {
  const data = new FormData()
  data.append('file', file)
  for (const [key, value] of Object.entries(fields ?? {})) {
    if (value !== undefined) data.append(key, String(value))
  }
  if (project) data.append('project_id', String(project))
  if (folder) data.append('folder_id', String(folder))
  for (const tag of tags ?? []) data.append('tag_id', String(tag))
  return json<T>(path, { method: 'POST', body: data })
}

export const libraryApi = {
  projects: (trash = false) => json<Project[]>('/projects?trash=' + trash),
  restoreProject: (id: number) => request('/projects/' + id + '/restore', { method: 'POST' }),
  folders: () => json<Folder[]>('/folders'),
  tags: () => json<Tag[]>('/tags'),
  papers: (trash = false) => json<Paper[]>('/papers?trash=' + trash),
  project: (data: Partial<Project>, id?: number) => save<Project>('/projects', data, id),
  folder: (data: Partial<Folder>, id?: number) => save<Folder>('/folders', data, id),
  tag: (data: Partial<Tag>, id?: number) => save<Tag>('/tags', data, id),
  detail: (id: number) => json<Paper>('/papers/' + id),
  paper: (data: Partial<Paper>, id?: number) => save<Paper>('/papers', data, id),
  remove: (
    kind: 'projects' | 'folders' | 'papers' | 'tags' | 'attachments',
    id: number,
    permanent = false,
  ) => request(`/${kind}/${id}` + (permanent ? '?permanent=true' : ''), { method: 'DELETE' }),
  restore: (id: number) => request(`/papers/${id}/restore`, { method: 'POST' }),
  file: (
    file: File,
    project?: number,
    folder?: number,
    tags?: number[],
    binding?: { paper_id?: number; expected_sha256: string },
  ) =>
    upload<Paper & { duplicate?: boolean }>('/papers/import', file, project, folder, tags, binding),
  bibliography: (
    file: File,
    project?: number,
    folder?: number,
    tags?: number[],
    pairing?: { expected_sha256: string; targets: string },
  ) =>
    upload<{ imported: number; duplicates: number; paper_ids?: number[] }>(
      '/bibliography/import?summary=true' + (pairing ? '&with_ids=true' : ''),
      file,
      project,
      folder,
      tags,
      pairing,
    ),
  lookup: (identifier: string) =>
    json<Citation>('/bibliography/lookup?' + new URLSearchParams({ identifier })),
  attach: (id: number, file: File, kind: 'versions' | 'attachments') =>
    upload(`/papers/${id}/${kind}`, file),
  capture: () => json<{ count: number; failed: number }>('/capture/import', { method: 'POST' }),
  backups: () => json<Backup[]>('/backups'),
  backup: () => json<Backup>('/backups', { method: 'POST' }),
  restoreBackup: (name: string) =>
    request(`/backups/${encodeURIComponent(name)}/restore`, { method: 'POST' }),
}
