import type { Folder } from '../types/library'

export function folderTree(items: Folder[]) {
  const result: { id: number; name: string; depth: number }[] = []
  function visit(parent: number | null, path: string, depth: number) {
    for (const item of items)
      if (item.parent_id === parent) {
        const name = path + item.name
        result.push({ id: item.id, name, depth })
        visit(item.id, name + ' / ', depth + 1)
      }
  }
  visit(null, '', 0)
  return result
}

export function descendants(items: Folder[], id: number) {
  const result = new Set([id])
  for (const parent of result)
    for (const item of items) if (item.parent_id === parent) result.add(item.id)
  return result
}
