import { json, request } from '../../api/http'
export async function upload(blob: Blob) {
  const form = new FormData()
  form.append('file', blob, 'figure.png')
  const item = await json<{ id: number; sha256: string }>('/figures', {
    method: 'POST',
    body: form,
  })
  return item.id
}
export function localImage(name: string, id: number) {
  return '\n\n![' + name.replace(/[\[\]\n]/g, ' ') + '](rf-image:' + id + ')\n\n'
}
export const loadImage = async (key: number) =>
  URL.createObjectURL(await (await request('/figures/' + key)).blob())
