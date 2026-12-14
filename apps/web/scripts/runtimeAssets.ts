import { cpSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'
import type { Plugin } from 'vite'

// The language packages supply only data files. If a wrapper enters the module graph,
// its declarations must be reviewed separately before shipping JavaScript from it.
export function dataOnlyOcr(): Plugin {
  return {
    name: 'researchflow-ocr-data-only',
    apply: 'build',
    generateBundle() {
      for (const id of this.getModuleIds()) {
        if (id.replaceAll('\\', '/').includes('/@tesseract.js-data/')) {
          this.error('Review the OCR package notices before bundling language wrapper code')
        }
      }
    },
  }
}

// Vite serves this directory locally in development and copies it into dist in production.
export function prepareRuntimeAssets(root: string) {
  const publicDir = join(root, '.tmp', 'runtime-public')
  const vendor = join(publicDir, 'vendor')
  const pdf = join(vendor, 'pdf')
  const ocr = join(vendor, 'ocr')
  const modules = join(root, 'node_modules')
  mkdirSync(pdf, { recursive: true })
  mkdirSync(ocr, { recursive: true })
  for (const part of ['cmaps', 'standard_fonts', 'wasm', 'iccs', 'LICENSE']) {
    cpSync(join(modules, 'pdfjs-dist', part), join(pdf, part), { recursive: true })
  }
  for (const lang of ['eng', 'chi_sim']) {
    const file = lang + '.traineddata.gz'
    cpSync(join(modules, '@tesseract.js-data', lang, '4.0.0_best_int', file), join(ocr, file))
  }
  for (const file of ['worker.min.js', 'worker.min.js.LICENSE.txt']) {
    cpSync(join(modules, 'tesseract.js', 'dist', file), join(ocr, file))
  }
  const core = 'tesseract-core-lstm.wasm.js'
  cpSync(join(modules, 'tesseract.js-core', core), join(ocr, core))
  cpSync(join(modules, 'tesseract.js-core', 'LICENSE'), join(ocr, 'LICENSE'))
  return publicDir
}
