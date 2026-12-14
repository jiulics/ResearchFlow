import { getDocument, GlobalWorkerOptions, type PDFDocumentProxy } from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { request } from '../../api/http'
GlobalWorkerOptions.workerSrc = worker
export type Mark = {
  tag_ids?: number[]
  origin?: { paper_id: number; version_id: number; page: number } | null
  id: number
  kind: string
  rects: number[][]
  color: string
  text: string
  quote: string
  page: number
}
export type Picked = { quote: string; rects: number[][] }
export type Entry = { title: string; page: number }
export async function openPdf(id: number, version: number) {
  const data = await (await request('/papers/' + id + '/pdf?version_id=' + version)).arrayBuffer()
  const base = location.origin + '/vendor/pdf/'
  return getDocument({
    data,
    cMapUrl: base + 'cmaps/',
    cMapPacked: true,
    standardFontDataUrl: base + 'standard_fonts/',
    wasmUrl: base + 'wasm/',
    iccUrl: base + 'iccs/',
  }).promise
}
export async function outline(doc: PDFDocumentProxy) {
  const entries: Entry[] = []
  type Nodes = NonNullable<Awaited<ReturnType<PDFDocumentProxy['getOutline']>>>
  async function visit(nodes: Nodes) {
    for (const node of nodes) {
      const dest = typeof node.dest === 'string' ? await doc.getDestination(node.dest) : node.dest
      if (dest?.length) {
        const page = typeof dest[0] === 'number' ? dest[0] : await doc.getPageIndex(dest[0])
        entries.push({ title: node.title, page: page + 1 })
      }
      await visit(node.items)
    }
  }
  await visit((await doc.getOutline()) || [])
  return entries
}
export async function ocr(
  doc: PDFDocumentProxy,
  number: number,
  onProgress: (msg: string) => void,
) {
  const { createWorker } = await import('tesseract.js')
  const url = location.origin + '/vendor/ocr/'
  const page = await doc.getPage(number)
  const canvas = document.createElement('canvas')
  const { width, height } = page.getViewport({ scale: 1 })
  const viewport = page.getViewport({ scale: Math.min(2.8, 3000 / Math.max(width, height)) })
  canvas.width = viewport.width
  canvas.height = viewport.height
  await page.render({ canvas, viewport }).promise
  const engine = await createWorker(['eng', 'chi_sim'], 1, {
    workerPath: url + 'worker.min.js',
    corePath: url + 'tesseract-core-lstm.wasm.js',
    langPath: url,
    logger: ({ status, progress }) =>
      onProgress(
        status === 'recognizing text'
          ? '识别中 ' + Math.round(progress * 100) + '%'
          : '载入本地语言包…',
      ),
  })
  try {
    return (await engine.recognize(canvas)).data.text.trim()
  } finally {
    await engine.terminate()
  }
}
export function position([x, y, w, h]: number[]) {
  return { left: x * 100 + '%', top: y * 100 + '%', width: w * 100 + '%', height: h * 100 + '%' }
}
export function selection(layer: HTMLElement): Picked {
  const selected = window.getSelection()
  const empty = { quote: '', rects: [] }
  if (!selected?.rangeCount || !selected.toString().trim()) return empty
  const range = selected.getRangeAt(0)
  if (!layer.contains(range.commonAncestorContainer)) return empty
  const box = layer.parentElement!.getBoundingClientRect()
  const rects = Array.from(range.getClientRects()).flatMap((r) => {
    const x = Math.max(box.left, r.left)
    const y = Math.max(box.top, r.top)
    const width = Math.min(box.right, r.right) - x
    const height = Math.min(box.bottom, r.bottom) - y
    if (width <= 0 || height <= 0) return []
    return [
      [(x - box.x) / box.width, (y - box.y) / box.height, width / box.width, height / box.height],
    ]
  })
  if (!rects.length) return empty
  return { quote: selected.toString().trim(), rects }
}
