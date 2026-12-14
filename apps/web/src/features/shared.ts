import { json, request } from '../api/http'
export const send = <T>(path: string, body: unknown, method = 'POST') =>
  json<T>(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
export async function download(path: string, name: string, body?: unknown) {
  const response = await request(
    path,
    body
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }
      : undefined,
  )
  saveBlob(await response.blob(), name)
}
export function saveBlob(blob: Blob, name: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = name.replace(/[\\/:*?"<>|]/g, '_')
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 60000)
}
export type Model = {
  url: string
  model: string
  glossary: string
  configured: boolean
  key_saved: boolean
}
export const defaultModel = (): Model => ({
  url: 'http://127.0.0.1:11434/v1',
  model: '',
  glossary: '',
  configured: false,
  key_saved: false,
})
