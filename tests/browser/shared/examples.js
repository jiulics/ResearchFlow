import { createHash } from 'node:crypto'
import { fileURLToPath } from 'node:url'

export const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex')

export function exampleFile(name) {
  return fileURLToPath(
    new URL(`../../../examples/${name.toLowerCase()}/results.csv`, import.meta.url),
  )
}
