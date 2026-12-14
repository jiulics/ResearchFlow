import { test as base, expect } from '@playwright/test'
import { exampleFile } from '../shared/examples.js'
import { WorkbenchPage, isUpload } from './workbench-page.js'

export { expect }
export const metric = 'metrics/mAP50-95(B)'
export const metadata = { dataset: 'Orchard-demo', seed: '42', evaluation: '验证集 640×640' }
export const csv = (input) => ({
  name: 'results.csv',
  mimeType: 'text/csv',
  buffer: Buffer.from(input),
})

export const test = base.extend({
  app: async ({ page }, use) => {
    const app = new WorkbenchPage(page)
    const errors = []
    const imports = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('response', (response) => {
      if (isUpload(response) && response.status() === 201) imports.push(response.json())
    })
    const response = await page.goto('/')
    expect(response.status(), 'The workbench build must be available at /').toBe(200)
    await expect(page.locator('#open-import')).toBeEnabled()
    expect(await app.listRuns()).toEqual([])
    try {
      await use(app)
    } finally {
      // Only remove runs created by this browser context, even on failed assertions.
      const created = new Set((await Promise.all(imports)).map((run) => run.id))
      for (const { id } of await app.listRuns()) {
        if (!created.has(id)) continue
        const response = await page.request.delete(`/api/runs/${id}`)
        expect(response.status()).toBe(204)
      }
      expect(await app.listRuns()).toEqual([])
      expect(errors).toEqual([])
    }
  },

  pair: async ({ app }, use) => {
    const baseline = await app.importRun('Baseline', exampleFile('baseline'), metadata)
    const augment = await app.importRun('Augment', exampleFile('augment'), metadata)
    await app.metric.selectOption(metric)
    await app.selectEpoch(74)
    await use({ baseline, augment })
  },

  sparse: async ({ app }, use) => {
    await app.importRun('Augment', exampleFile('augment'), metadata)
    const input = csv(`\uFEFFepoch,${metric}\r\n0,0\r\n\r\n74,\r\n100,NaN\r\n`)
    const run = await app.importRun('Sparse', input, { seed: '0' })
    await use(run)
  },
})
