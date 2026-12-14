import { maxLogBytes } from './source'

export type Reader = Pick<FileSystemFileHandle, 'getFile'>
export type Entry = (Reader & { kind: 'file'; name: string }) | Directory
export type Directory = {
  name: string
  kind: 'directory'
  values(): AsyncIterable<Entry>
  getDirectoryHandle(name: string): Promise<Directory>
  getFileHandle(name: string): Promise<Reader>
}
export type Candidate = {
  path: string
  size: number
  modified: number
  change?: 'added' | 'modified'
} & ({ reader: Reader } | { file: File })
export type Discovery = {
  name: string
  items: Candidate[]
  scanned: number
  oversized: number
  failed: number
  partial: boolean
}

const limits = { depth: 6, folders: 350, entries: 8000, matches: 300 }
const skip = new Set([
  '__pycache__',
  'venv',
  'node_modules',
  'site-packages',
  'build',
  'dist',
  'cache',
  'weights',
  'checkpoints',
  'datasets',
  'dataset',
  'images',
  'labels',
  'media',
])
const candidateName =
  /^(?:results?|metrics|history|progress|train|training|log|(?:train|training|val|validation|eval|test)[_-](?:log|metrics|history|results))\.csv$/i

function validFolder(name: string) {
  return !!name && !name.startsWith('.') && !skip.has(name.toLowerCase())
}

function empty(name: string): Discovery {
  return { name, items: [], scanned: Date.now(), oversized: 0, failed: 0, partial: false }
}

function finish(result: Discovery, previous?: Discovery) {
  result.scanned = Date.now()
  if (previous) {
    const seen = new Map(previous.items.map((item) => [item.path, item]))
    for (const item of result.items) {
      const old = seen.get(item.path)
      if (!old) item.change = 'added'
      else if (old.modified !== item.modified || old.size !== item.size) item.change = 'modified'
    }
  }
  result.items.sort((a, b) => b.modified - a.modified || a.path.localeCompare(b.path))
  return result
}

function collect(result: Discovery, path: string, file: File, reader?: Reader) {
  if (file.size > maxLogBytes) {
    result.oversized++
    return
  }
  result.items.push({
    path,
    modified: file.lastModified,
    size: file.size,
    ...(reader ? { reader } : { file }),
  })
}

// Resolve only the selected path on each refresh, including atomic file replacements.
function reader(root: Directory, path: string): Reader {
  return {
    async getFile() {
      const parts = path.split('/')
      const name = parts.pop()!
      let parent = root
      for (const part of parts) parent = await parent.getDirectoryHandle(part)
      return (await parent.getFileHandle(name)).getFile()
    },
  }
}

export async function discover(
  root: Directory,
  signal: AbortSignal,
  previous?: Discovery,
): Promise<Discovery> {
  const result = empty(root.name)
  const folders = [{ directory: root, prefix: '', depth: 0 }]
  let entries = 0
  for (const { directory, prefix, depth } of folders) {
    signal.throwIfAborted()
    try {
      for await (const child of directory.values()) {
        signal.throwIfAborted()
        if (++entries > limits.entries || result.items.length >= limits.matches) {
          result.partial = true
          return finish(result, previous)
        }
        const path = prefix + child.name
        if (child.kind === 'directory') {
          if (!validFolder(child.name)) continue
          if (depth >= limits.depth || folders.length >= limits.folders) result.partial = true
          else folders.push({ directory: child, prefix: path + '/', depth: depth + 1 })
        } else if (candidateName.test(child.name)) {
          try {
            collect(result, path, await child.getFile(), reader(root, path))
          } catch {
            result.failed++
          }
        }
      }
    } catch (e) {
      signal.throwIfAborted()
      if (directory === root) throw e
      result.failed++
    }
  }
  signal.throwIfAborted()
  return finish(result, previous)
}

// webkitdirectory provides a static file list. Keep only eligible CSV references.
export function discoverFiles(files: FileList | File[]): Discovery {
  const result = empty(files[0]?.webkitRelativePath.split('/')[0] || '已选目录')
  for (let i = 0; i < files.length; i++) {
    if (i >= limits.entries || result.items.length >= limits.matches) {
      result.partial = true
      break
    }
    const file = files[i]
    if (!candidateName.test(file.name)) continue
    const parts = file.webkitRelativePath.split('/').slice(1, -1)
    if (!parts.every(validFolder)) continue
    if (parts.length > limits.depth) {
      result.partial = true
      continue
    }
    collect(result, [...parts, file.name].join('/'), file)
  }
  return finish(result)
}

export function recent(item: Candidate, scanned: number) {
  return item.modified <= scanned && scanned - item.modified <= 300000
}
