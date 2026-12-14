import { send } from '../shared'

type Selection = {
  upload: string[]
  reuse: string[]
  excluded: string[]
  added: string[]
  modified: string[]
  removed: string[]
}
export type Preview = Selection & { files: File[]; manifest: string; size: number; ignored: number }
const code = /\.(py|yaml|yml|cfg|txt|toml|json)$/
const blocked =
  /(^|\/)(?:[.]|data\/|datasets?\/|weights\/|runs\/|secrets\/|outputs?\/|node_modules\/|checkpoints\/|venv\/)/i

async function digest(file: File) {
  const sum = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
  return Array.from(new Uint8Array(sum), (v) => v.toString(16).padStart(2, '0')).join('')
}

export async function prepare(serverId: number, input: File[], base?: string): Promise<Preview> {
  const candidates = new Map<string, File>()
  const files: Record<string, string> = {}
  const rules: Record<string, string> = {}
  for (const file of input) {
    const parts = file.webkitRelativePath.split('/').slice(1)
    const path = parts.join('/')
    if (file.name === '.gitignore' && !blocked.test(parts.slice(0, -1).join('/') + '/')) {
      if (file.size > 262144) throw new Error('.gitignore 超过 256 KiB，请精简规则后重试。')
      rules[parts.slice(0, -1).join('/')] = await file.text()
    } else if (code.test(path) && !blocked.test(path)) {
      if (file.size > 10 * 1024 * 1024) throw new Error(path + ' 超过上传上限。')
      candidates.set(path, file)
      files[path] = await digest(file)
    }
  }
  const body = { files, rules, base_id: base || null }
  const manifest = JSON.stringify(body)
  if (new Blob([manifest]).size > 1000000) throw new Error('文件清单过大，请选择更小的目录。')
  const result = await send<Selection>('/servers/' + serverId + '/preview', body)
  const uploads = result.upload.map((name) => candidates.get(name)!)
  return {
    ...result,
    files: uploads,
    manifest,
    size: uploads.reduce((total, f) => total + f.size, 0),
    ignored: input.length - candidates.size + result.excluded.length,
  }
}
