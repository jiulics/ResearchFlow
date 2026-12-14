import { build } from 'vite'
import { expect, it } from 'vitest'
import { dataOnlyOcr } from '../scripts/runtimeAssets'

function bundle(name: string) {
  const id = '\0fixture/node_modules/' + name + '/index.js'
  return build({
    configFile: false,
    publicDir: false,
    logLevel: 'silent',
    build: { write: false, rolldownOptions: { input: 'ocr-fixture' } },
    plugins: [
      dataOnlyOcr(),
      {
        name: 'synthetic-ocr-module',
        resolveId(source) {
          if (source === 'ocr-fixture') return id
        },
        load(source) {
          if (source === id) return 'console.log("synthetic")'
        },
      },
    ],
  })
}

it('ships the OCR engine without bundling code from the language data packages', async () => {
  await expect(bundle('tesseract.js')).resolves.toBeDefined()
  for (const lang of ['eng', 'chi_sim']) {
    await expect(bundle('@tesseract.js-data/' + lang)).rejects.toThrow('OCR package notices')
  }
})
