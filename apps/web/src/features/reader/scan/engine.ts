import type { PDFDocumentProxy } from 'pdfjs-dist'

async function render(doc: PDFDocumentProxy, number: number) {
  const page = await doc.getPage(number)
  const canvas = document.createElement('canvas')
  const { width, height } = page.getViewport({ scale: 1 })
  const viewport = page.getViewport({ scale: Math.min(2.8, 3000 / Math.max(width, height)) })
  canvas.width = viewport.width
  canvas.height = viewport.height
  await page.render({ canvas, viewport }).promise
  return canvas
}

export async function createScanner(onProgress: (message: string) => void) {
  const { createWorker } = await import('tesseract.js')
  const url = location.origin + '/vendor/ocr/'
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
  return {
    async read(doc: PDFDocumentProxy, page: number) {
      const canvas = await render(doc, page)
      try {
        return (await engine.recognize(canvas)).data.text.trim()
      } finally {
        canvas.width = canvas.height = 0
      }
    },
    close: () => engine.terminate(),
  }
}

export async function ocr(
  doc: PDFDocumentProxy,
  number: number,
  onProgress: (message: string) => void,
) {
  const scanner = await createScanner(onProgress)
  try {
    return await scanner.read(doc, number)
  } finally {
    await scanner.close()
  }
}
