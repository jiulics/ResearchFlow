import { readFile } from 'node:fs/promises'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

// Inspect the actual download through the locked Python readers on Windows and Linux.
export async function readExport(download, extension) {
  const bytes = await readFile(await download.path())
  const project = fileURLToPath(new URL('../../../apps/api', import.meta.url))
  const inspect = `
import json, sys
from io import BytesIO
from pypdf import PdfReader
from docx import Document
source = BytesIO(sys.stdin.buffer.read())
if sys.argv[1] == 'pdf':
    print(json.dumps([page.extract_text() for page in PdfReader(source).pages]))
else:
    doc = Document(source)
    lines = [p.text for p in doc.paragraphs]
    if sys.argv[1] == 'bilingual':
        lines.extend(cell.text for table in doc.tables for row in table.rows for cell in row.cells)
    print(json.dumps(lines))
`
  const args = [
    'run',
    '--project',
    project,
    '--locked',
    '--no-sync',
    'python',
    '-c',
    inspect,
    extension,
  ]
  return JSON.parse(execFileSync('uv', args, { input: bytes, windowsHide: true }).toString())
}
